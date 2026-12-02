import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta

import pytest

from laclaugpt_visualization.ai26_ops import PREFIX, Status, publish, snapshot

NOW = datetime(2026, 1, 1, tzinfo=UTC)
STATUS = Status("analysis", "worker-1", "machine-1", "boot-1", NOW.isoformat(),
                "busy", "heartbeat", "info", {"processed": 3})


class FakeRedis:
    def __init__(self):
        self.values = {}
        self.events = []

    def pipeline(self, transaction):
        assert transaction
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def set(self, key, value, ex):
        assert ex > 0
        self.values[key] = value

    def xadd(self, key, fields, maxlen, approximate):
        assert key == f"{PREFIX}:events" and not approximate
        self.events.insert(0, ("1-0", fields))
        self.events = self.events[:maxlen]

    def execute(self):
        pass

    def scan_iter(self, match, count):
        return (k for k in self.values if k.startswith(match[:-1]))

    def get(self, key):
        return self.values.get(key)

    def exists(self, key):
        return key in self.values

    def xrevrange(self, key, count):
        return self.events[:count]


def test_status_liveness_restart_and_history():
    client = FakeRedis()
    assert publish(client, STATUS)
    assert snapshot(client, now=NOW)["workers"][0]["liveness"] == "live"
    client.values.pop(f"{PREFIX}:status:analysis:worker-1")
    assert snapshot(client, now=NOW)["workers"][0]["liveness"] == "stale"
    assert publish(client, replace(STATUS, boot="boot-2", event="started"))
    result = snapshot(client, now=NOW)
    assert result["workers"][0]["status"]["boot"] == "boot-2"
    assert len(result["events"]) == 2
    assert snapshot(client, now=NOW + timedelta(seconds=90))["workers"][0]["liveness"] == "stale"


def test_reject_cross_project_and_raw_payload():
    client = FakeRedis()
    for bad in (replace(STATUS, project="ep24"), replace(STATUS, machine="https://example.invalid"),
                replace(STATUS, counters={"private": 1})):
        with pytest.raises(ValueError):
            publish(client, bad)
    client.values[f"{PREFIX}:last:analysis:worker-1"] = json.dumps(
        {**asdict(STATUS), "message": "private corpus"}
    )
    assert snapshot(client, now=NOW)["workers"] == []


def test_outage():
    class Down(FakeRedis):
        def pipeline(self, transaction):
            raise ConnectionError

        def scan_iter(self, match, count):
            raise ConnectionError

    assert not publish(Down(), STATUS)
    assert not snapshot(Down())["available"]
