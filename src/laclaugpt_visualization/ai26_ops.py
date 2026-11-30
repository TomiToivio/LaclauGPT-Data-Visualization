"""Private AI26 operational telemetry contract (no research payloads)."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from itertools import islice

from .worker_status import _default_operational_errors

PREFIX = "laclaugpt:ai26:ops:v1"
COMPONENTS = frozenset({"collection", "analysis", "visualization", "hermes", "storage"})
STATES = frozenset({"idle", "running", "busy", "degraded", "offline", "draining"})
EVENTS = frozenset({"heartbeat", "started", "completed", "failed", "retry", "config_ack"})
SEVERITIES = frozenset({"info", "warning", "error"})
COUNTERS = frozenset({"processed", "failed", "retried", "backlog", "queue_age_seconds"})
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,64}\Z")


@dataclass(frozen=True)
class Status:
    component: str
    instance: str
    machine: str
    boot: str
    timestamp: str
    state: str
    event: str
    severity: str
    counters: dict[str, int]
    config_revision: str = ""
    project: str = "ai26"
    version: int = 1

    def validate(self):
        if self.project != "ai26" or self.version != 1:
            raise ValueError("Incorrect telemetry scope")
        if self.component not in COMPONENTS or self.state not in STATES:
            raise ValueError("Unknown component or state")
        if self.event not in EVENTS or self.severity not in SEVERITIES:
            raise ValueError("Unknown event or severity")
        for value in (self.instance, self.machine, self.boot):
            if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
                raise ValueError("Invalid private alias")
        if self.config_revision and not IDENTIFIER.fullmatch(self.config_revision):
            raise ValueError("Invalid configuration revision")
        if not isinstance(self.counters, dict) or any(
            k not in COUNTERS or type(v) is not int or not 0 <= v <= 10**12
            for k, v in self.counters.items()
        ):
            raise ValueError("Invalid counters")
        timestamp = datetime.fromisoformat(self.timestamp)
        if timestamp.tzinfo is None:
            raise ValueError("Timestamp must include timezone")
        return timestamp.astimezone(UTC)

    @classmethod
    def decode(cls, value):
        if not isinstance(value, (str, bytes)) or len(value) > 4096:
            raise ValueError("Invalid telemetry payload")
        raw = json.loads(value)
        # Reject unexpected fields rather than accidentally forwarding logs or notes.
        obj = cls(**raw)
        obj.validate()
        return obj

    def liveness(self, now, ttl=60):
        age = (now - self.validate()).total_seconds()
        if age < -5 or age > ttl:
            return "stale"
        return "offline" if self.state == "offline" else "live"


def publish(client, status: Status, ttl=60):
    """Publish atomically; use a dedicated timeout-bounded Redis client.

    Return False on transport failure; caller continues its normal workload.
    No exception detail, arbitrary text or raw log payload is published.
    """
    status.validate()
    if not 5 <= ttl <= 3600:
        raise ValueError("Unsupported heartbeat TTL")
    key = f"{PREFIX}:status:{status.component}:{status.instance}"
    payload = json.dumps(asdict(status), separators=(",", ":"))
    try:
        with client.pipeline(transaction=True) as pipe:
            pipe.set(key, payload, ex=ttl)
            pipe.set(key.replace(":status:", ":last:"), payload, ex=86400)
            pipe.xadd(f"{PREFIX}:events", {"status": payload}, maxlen=1000, approximate=False)
            pipe.execute()
    except _default_operational_errors():
        return False
    return True


def snapshot(client, *, now=None, ttl=60, limit=100):
    """Bound work and return only validated private AI26 projections."""
    if not 1 <= limit <= 200 or not 5 <= ttl <= 3600:
        raise ValueError("Unsupported telemetry bounds")
    now = now or datetime.now(UTC)
    workers, events = [], []
    try:
        keys = client.scan_iter(match=f"{PREFIX}:last:*", count=limit)
        for key in islice(keys, limit):
            try:
                obj = Status.decode(client.get(key))
                expected = f"{PREFIX}:last:{obj.component}:{obj.instance}"
                if key not in (expected, expected.encode()):
                    continue
                live = client.exists(expected.replace(":last:", ":status:"))
                workers.append({"status": asdict(obj), "liveness": (
                    obj.liveness(now, ttl) if live else "stale"
                )})
            except (TypeError, ValueError, OverflowError):
                continue
        for _, fields in client.xrevrange(f"{PREFIX}:events", count=limit):
            try:
                obj = Status.decode(fields.get("status", fields.get(b"status")))
                events.append(asdict(obj))
            except (TypeError, ValueError, OverflowError):
                continue
    except _default_operational_errors():
        return {"available": False, "workers": [], "events": []}
    return {"available": True, "workers": workers, "events": events}
