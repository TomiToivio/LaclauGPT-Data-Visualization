"""Send project-scoped requests and read responses from Redis; no requests occur at import."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from laclaugpt_visualization.ai26_database import AI26_PROJECT_ID, _now, ai26_namespace
from laclaugpt_visualization.config import Settings

MUTABLE_VISUALIZATION_SETTINGS = frozenset(
    {
        "refresh_seconds",
        "default_time_range_days",
        "graph_max_nodes",
        "graph_max_edges",
        "vector_max_results",
        "enabled_plugins",
    }
)


def _decode(value: Any) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def ai26_redis_contract(settings: Settings) -> dict[str, str]:
    ns = ai26_namespace(settings)
    return {
        "visualization_settings": ns.settings_key("visualization", "current"),
        "config_events": ns.stream_key("config-events"),
        "rag_messages": ns.stream_key("messages:rag"),
    }


def _redis_client(settings: Settings):
    try:
        import redis
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Install laclaugpt-data-visualization[remote] for Redis") from exc
    return redis.Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=1.5,
        socket_timeout=2.0,
        decode_responses=False,
    )


@dataclass(slots=True)
class RedisAI26ControlPlane:
    """Project-scoped Redis Streams/settings adapter using the shared coordination contract."""

    client: Any
    settings: Settings

    @property
    def keys(self) -> Mapping[str, str]:
        return ai26_redis_contract(self.settings)

    def effective_visualization_config(self) -> dict[str, Any]:
        raw = self.client.get(self.keys["visualization_settings"])
        if raw is None:
            return {"revision": None, "values": {}}
        payload = json.loads(_decode(raw))
        if not isinstance(payload, dict):
            raise TypeError("visualization settings pointer must be a JSON object")
        values = payload.get("values", payload.get("config", payload))
        if not isinstance(values, dict):
            values = {}
        redacted = {
            key: value
            for key, value in values.items()
            if not any(token in key.lower() for token in ("secret", "password", "token", "key"))
        }
        return {
            "revision": payload.get("revision") or payload.get("version"),
            "values": redacted,
        }

    def publish_visualization_config(
        self,
        changes: Mapping[str, Any],
        *,
        actor: str,
        reason: str,
    ) -> str:
        unknown = set(changes) - MUTABLE_VISUALIZATION_SETTINGS
        if unknown:
            raise ValueError("settings are read-only or unsupported: " + ", ".join(sorted(unknown)))
        if not reason.strip():
            raise ValueError("a reason is required")
        request_id = str(uuid4())
        self.client.xadd(
            self.keys["config_events"],
            {
                "project_id": AI26_PROJECT_ID,
                "request_id": request_id,
                "correlation_id": request_id,
                "sender": "visualization-ui",
                "recipient": "visualization",
                "message_type": "config.publish",
                "created_at": _now(),
                "body": json.dumps(
                    {"changes": dict(changes), "actor": actor, "reason": reason},
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            },
            maxlen=10000,
            approximate=True,
        )
        return request_id

    def rag_request(
        self,
        question: str,
        *,
        actor: str,
        filters: Mapping[str, Any] | None = None,
    ) -> str:
        if not question.strip():
            raise ValueError("question must not be empty")
        request_id = str(uuid4())
        self.client.xadd(
            self.keys["rag_messages"],
            {
                "project_id": AI26_PROJECT_ID,
                "request_id": request_id,
                "correlation_id": request_id,
                "sender": "visualization-ui",
                "recipient": "rag",
                "message_type": "rag.query",
                "created_at": _now(),
                "body": json.dumps(
                    {
                        "question": question.strip(),
                        "filters": dict(filters or {}),
                        "actor": actor,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            },
            maxlen=10000,
            approximate=True,
        )
        return request_id

    def rag_response(self, correlation_id: str, *, scan: int = 100) -> dict[str, Any] | None:
        for message_id, raw in self.client.xrevrange(
            self.keys["rag_messages"], count=max(1, min(scan, 500))
        ):
            item = {_decode(key): _decode(value) for key, value in raw.items()}
            if item.get("correlation_id") != correlation_id:
                continue
            if item.get("message_type") not in {"rag.response", "rag.answer", "response"}:
                continue
            try:
                parsed = json.loads(item.get("body", "{}"))
            except json.JSONDecodeError:
                parsed = {"answer": item.get("body", "")}
            parsed["stream_message_id"] = _decode(message_id)
            return parsed
        return None
