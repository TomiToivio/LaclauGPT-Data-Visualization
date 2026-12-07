from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from laclaugpt_visualization.ai26_dashboard import (
    LiveSnapshot,
    RedisAI26ControlPlane,
    _merge_record,
    ai26_collection_names,
    ai26_redis_contract,
    apply_ai26_filters,
    load_ai26_snapshot,
)
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.data import normalize_frame


class FakeRedis:
    def __init__(self):
        self.values = {}
        self.streams = {}

    def get(self, key):
        return self.values.get(key)

    def xadd(self, key, fields, maxlen=None, approximate=None):
        stream = self.streams.setdefault(key, [])
        message_id = f"{len(stream) + 1}-0".encode()
        encoded = {
            (k.encode() if isinstance(k, str) else k): (v.encode() if isinstance(v, str) else v)
            for k, v in fields.items()
        }
        stream.append((message_id, encoded))
        return message_id

    def xrevrange(self, key, count=100):
        return list(reversed(self.streams.get(key, [])))[:count]


def settings(**overrides):
    values = {
        "project_id": "ai26",
        "profile": "server",
        "machine": "linux-server",
        "execution": "web-service",
        "storage": "distributed",
        "storage_backend": "mongodb",
        "data_backend": "mongodb",
        "cache_backend": "redis",
        "object_backend": "s3",
        "messaging_backend": "redis",
        "mongodb_uri": "mongodb://example.invalid",
        "redis_url": "redis://example.invalid",
        "s3_endpoint_url": "https://object.example.invalid",
        "s3_bucket": "private-bucket",
    }
    values.update(overrides)
    return Settings(**values)


def test_ai26_uses_current_pipeline_collections_and_project_namespace():
    cfg = settings()
    names = ai26_collection_names(cfg)
    assert names["records"] == "ai26__records"
    assert names["processing"] == "ai26__processing"
    assert names["analyzed"] == "ai26__analysis_results"
    assert names["relations"] == "ai26__relations"

    redis = ai26_redis_contract(cfg)
    assert redis["visualization_settings"] == "laclaugpt:ai26:settings:visualization:current"
    assert redis["config_events"] == "laclaugpt:ai26:stream:config-events"
    assert redis["rag_messages"] == "laclaugpt:ai26:stream:messages:rag"


def test_ai26_rejects_cross_project_configuration():
    with pytest.raises(ValueError, match="requires"):
        ai26_collection_names(settings(project_id="ep24"))


def test_merge_preserves_multilabel_formations_and_source_identity():
    merged = _merge_record(
        {"source_url": "https://example.test/post/1", "text": "hello"},
        {"formations": ["critical_ai", "left_techno_optimism"], "uncertainties": ["provisional"]},
    )
    assert merged["source_url"] == "https://example.test/post/1"
    assert merged["formations"] == ["critical_ai", "left_techno_optimism"]
    assert merged["uncertainties"] == ["provisional"]


def test_filters_keep_multilabel_records():
    frame = normalize_frame(
        pd.DataFrame(
            [
                {
                    "source_url": "a",
                    "source_platform": "x",
                    "source_country": "FI",
                    "source_language": "fi",
                    "formations": ["critical_ai", "accelerationist"],
                    "summary": "AI debate",
                },
                {
                    "source_url": "b",
                    "source_platform": "telegram",
                    "source_country": "US",
                    "source_language": "en",
                    "formations": ["doomer"],
                    "summary": "risk debate",
                },
            ]
        )
    )
    filtered = apply_ai26_filters(frame, {"formations": ["critical_ai"]})
    assert filtered["source_url"].tolist() == ["a"]


def test_config_publish_is_allowlisted_and_stream_based():
    client = FakeRedis()
    cfg = settings()
    control = RedisAI26ControlPlane(client, cfg)
    request_id = control.publish_visualization_config(
        {"refresh_seconds": 15}, actor="researcher", reason="faster monitoring"
    )
    assert request_id
    stream = client.streams["laclaugpt:ai26:stream:config-events"]
    _, payload = stream[-1]
    decoded = {k.decode(): v.decode() for k, v in payload.items()}
    assert decoded["message_type"] == "config.publish"
    assert json.loads(decoded["body"])["changes"] == {"refresh_seconds": 15}

    with pytest.raises(ValueError, match="read-only"):
        control.publish_visualization_config(
            {"mongodb_uri": "secret"}, actor="researcher", reason="must fail"
        )


def test_rag_request_and_response_preserve_correlation_and_evidence_ids():
    client = FakeRedis()
    cfg = settings()
    control = RedisAI26ControlPlane(client, cfg)
    request_id = control.rag_request(
        "What changed?", actor="researcher", filters={"formations": ["critical_ai"]}
    )
    key = "laclaugpt:ai26:stream:messages:rag"
    client.xadd(
        key,
        {
            "project_id": "ai26",
            "request_id": "response-1",
            "correlation_id": request_id,
            "sender": "rag",
            "recipient": "visualization-ui",
            "message_type": "rag.response",
            "created_at": "2026-09-17T12:00:00+00:00",
            "body": json.dumps(
                {
                    "answer": "A bounded synthetic answer",
                    "evidence": [{"source_record_id": "record-123"}],
                }
            ),
        },
    )
    response = control.rag_response(request_id)
    assert response["answer"] == "A bounded synthetic answer"
    assert response["evidence"][0]["source_record_id"] == "record-123"


def test_live_snapshot_freshness_fields_are_explicit():
    now = datetime.now(UTC)
    snapshot = LiveSnapshot(
        frame=pd.DataFrame(),
        counts={"records": 0, "analyzed": 1, "processing": 0},
        failures=(),
        loaded_at=now.isoformat(),
        query_ms=1,
        page_size=100,
        newest_analyzed_at=(now - timedelta(hours=2)).isoformat(),
        analyzed_age_hours=2.0,
    )
    assert snapshot.newest_analyzed_at
    assert snapshot.analyzed_age_hours == 2.0


def test_issue165_freshness_and_count_use_canonical_durable_results(monkeypatch):
    """Frozen legacy analyzed rows must not drive the operator health indicator."""

    now = datetime.now(UTC)
    accessed = []

    class Cursor:
        def __init__(self, rows):
            self.rows = rows

        def sort(self, *args, **kwargs):
            return self

        def limit(self, limit):
            return self.rows[:limit]

    class Collection:
        def __init__(self, name):
            self.name = name

        def find(self, query):
            assert query == {"project_id": "ai26"}
            accessed.append((self.name, "find"))
            if self.name == "ai26__analysis_results":
                return Cursor([{"source_url": "https://example.test/1", "created_at": now}])
            return Cursor([])

        def aggregate(self, pipeline, **kwargs):
            # #757: the snapshot now selects one current result per source and counts documents
            # through an aggregation. The fake re-applies the policy in Python, so returning its
            # own rows (and the document count) is faithful to what MongoDB would answer.
            if any("$count" in stage for stage in pipeline):
                return [{"documents": self.count_documents({"project_id": "ai26"})}]
            return self.find({"project_id": "ai26"}).rows

        def count_documents(self, query):
            assert query == {"project_id": "ai26"}
            accessed.append((self.name, "count"))
            return {"ai26__records": 1, "ai26__analysis_results": 127,
                    "ai26__processing": 8}[self.name]

        def find_one(self, query, *, sort, projection):
            accessed.append((self.name, "freshness"))
            assert query["project_id"] == "ai26"
            assert query["created_at"] == {"$exists": True, "$ne": None}
            assert sort == [("created_at", -1)]
            return {"created_at": now}

    class Database:
        def __getitem__(self, name):
            assert name != "ai26__analyzed", "legacy collection must not be consulted"
            return Collection(name)

    class Client:
        def __getitem__(self, name):
            return Database()

        def close(self):
            pass

    from laclaugpt_visualization import ai26_database
    monkeypatch.setattr(ai26_database, "_mongo_client", lambda settings: Client())
    snapshot = load_ai26_snapshot(settings())
    assert snapshot.counts["analyzed"] == 127
    assert snapshot.newest_analyzed_at is not None
    assert snapshot.analyzed_age_hours is not None
    assert snapshot.analyzed_age_hours < 1
    assert ("ai26__analysis_results", "find") in accessed
    assert ("ai26__analysis_results", "count") in accessed
    assert ("ai26__analysis_results", "freshness") in accessed


def test_issue165_monitor_renders_only_one_freshness_indicator(monkeypatch):
    from laclaugpt_visualization import ai26_monitor_page

    messages = []
    monkeypatch.setattr(ai26_monitor_page.st, "caption", lambda text: messages.append(text))
    monkeypatch.setattr(ai26_monitor_page.st, "warning", lambda text: messages.append(text))
    monkeypatch.setattr(ai26_monitor_page, "monitor", lambda frame: {
        "formations": pd.DataFrame(), "signifiers": pd.DataFrame(), "actors": pd.DataFrame()
    })
    monkeypatch.setattr(ai26_monitor_page, "timeline_counts", lambda frame: pd.DataFrame())

    class Column:
        def metric(self, label, value, help=None):
            # Mirror st.metric's signature: the Monitor row labels its scope with `help=`.
            pass

        # The chart grid renders inside `with column:` and labels each chart with
        # column.markdown, so the stub needs the container protocol and those calls.
        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            return False

        def markdown(self, *args, **kwargs):
            pass

        def caption(self, *args, **kwargs):
            pass

        def plotly_chart(self, *args, **kwargs):
            pass

    monkeypatch.setattr(ai26_monitor_page.st, "columns", lambda count: [Column() for _ in range(count)])
    snapshot = LiveSnapshot(
        frame=pd.DataFrame(), counts={"records": 1, "analyzed": 127, "processing": 8},
        failures=(), loaded_at=datetime.now(UTC).isoformat(), query_ms=1, page_size=100,
        newest_analyzed_at=datetime.now(UTC).isoformat(), analyzed_age_hours=0.1,
    )
    ai26_monitor_page._monitor(snapshot, pd.DataFrame())
    assert sum("Analysis freshness:" in str(message) for message in messages) == 1
    assert not any("Analysis is stale" in str(message) for message in messages)
