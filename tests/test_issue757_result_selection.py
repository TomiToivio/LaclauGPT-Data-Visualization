"""Issue #757 (visualization half): the dashboard must count documents, not result rows.

The Analysis store appends a re-analysis under a new idempotency key, so 6,380 result rows described
4,594 documents on the live store (908 duplicated sources, 1,786 surplus rows). The dashboard counted
rows, and its join kept whichever duplicate was visited last — which, sorted newest-first, is the
*oldest* analysis. These tests pin the corrected read path.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from laclaugpt_visualization import ai26_database
from laclaugpt_visualization.result_selection import (
    SELECTION_POLICY,
    build_pipeline,
    count_current_results,
    select_current_results,
)

NOW = datetime(2026, 12, 7, 12, tzinfo=UTC)


class Collection:
    """Minimal pymongo stand-in: aggregate re-applies the policy in Python, as the real one does."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.pipelines: list[list[dict]] = []
        self.writes: list[str] = []

    def aggregate(self, pipeline, **kwargs):
        self.pipelines.append(pipeline)
        if any("$count" in stage for stage in pipeline):
            sources = {row.get("source_url") or f"_id:{row.get('_id')}" for row in self.rows}
            return [{"documents": len(sources)}] if self.rows else []
        return list(self.rows)

    def find(self, query):
        self.writes.append("find")
        return Cursor(self.rows)

    # Any write would be a defect: this module is read-only.
    def update_one(self, *a, **kw):
        self.writes.append("update_one")
        raise AssertionError("result selection must never write")

    insert_one = update_many = delete_one = replace_one = update_one


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, *a, **kw):
        return self

    def limit(self, number):
        return self.rows[:number]

    def __iter__(self):
        return iter(self.rows)


def row(source, created, row_id, text="x"):
    return {
        "_id": row_id,
        "source_url": source,
        "created_at": created,
        "result": {"content": {"text": text}},
    }


# --- the selector ---------------------------------------------------------------------------


def test_one_current_result_per_document_and_the_newest_wins():
    duplicate = Collection(
        [
            row("https://example.test/a", NOW - timedelta(hours=6), "a-old"),
            row("https://example.test/a", NOW, "a-new"),
            row("https://example.test/b", NOW - timedelta(days=1), "b-only"),
        ]
    )

    selected = select_current_results(duplicate, project_id="ai26")

    assert len(selected) == 2, "3 rows, 2 documents"
    by_source = {item["source_url"]: item for item in selected}
    assert by_source["https://example.test/a"]["_id"] == "a-new"
    assert by_source["https://example.test/a"]["selection"]["superseded_count"] == 1
    assert by_source["https://example.test/b"]["selection"]["superseded_count"] == 0
    assert all(item["selection"]["policy"] == SELECTION_POLICY for item in selected)


def test_epoch_seconds_and_bson_dates_are_compared_on_one_clock():
    """Mixed legacy epoch floats and BSON dates cannot be ordered by one created_at sort."""
    epoch_newer = (NOW - timedelta(minutes=30)).timestamp()
    selected = select_current_results(
        Collection(
            [
                row("https://example.test/a", NOW - timedelta(hours=12), "bson-older"),
                row("https://example.test/a", epoch_newer, "epoch-newer"),
            ]
        ),
        project_id="ai26",
    )
    assert selected[0]["_id"] == "epoch-newer"


def test_equal_timestamps_break_deterministically():
    selected = [
        select_current_results(
            Collection(
                [
                    row("https://example.test/a", NOW, "id-a"),
                    row("https://example.test/a", NOW, "id-b"),
                ]
            ),
            project_id="ai26",
        )[0]["_id"]
        for _ in range(2)
    ]
    assert selected == ["id-b", "id-b"]


def test_rows_without_a_source_are_not_collapsed_together():
    """Grouping every unidentified row under "" would merge distinct documents."""
    selected = select_current_results(
        Collection(
            [
                {"_id": "x", "created_at": NOW, "result": {"text": "first"}},
                {"_id": "y", "created_at": NOW, "result": {"text": "second"}},
            ]
        ),
        project_id="ai26",
    )
    assert len(selected) == 2


def test_counting_documents_not_rows():
    collection = Collection(
        [
            row("https://example.test/a", NOW, "a1"),
            row("https://example.test/a", NOW - timedelta(hours=1), "a2"),
            row("https://example.test/b", NOW, "b1"),
        ]
    )
    assert count_current_results(collection, project_id="ai26") == 2


def test_the_pipeline_groups_by_source_and_sorts_newest_first_per_source():
    pipeline = build_pipeline(project_id="ai26", limit=10)
    group = next(stage["$group"] for stage in pipeline if "$group" in stage)
    assert group["_id"] == "$source_url"
    assert group["doc"] == {"$first": "$$ROOT"}
    assert any(stage.get("$sort") == {"_selection_ts": -1, "_id": -1} for stage in pipeline)
    # A limit applies after grouping, or it would truncate before selecting.
    assert pipeline[-1] == {"$limit": 10}


def test_selection_is_read_only():
    collection = Collection([row("https://example.test/a", NOW, "a1")])
    select_current_results(collection, project_id="ai26")
    count_current_results(collection, project_id="ai26")
    assert "update_one" not in collection.writes


# --- the dashboard read path ----------------------------------------------------------------


class FakeCollection(Collection):
    def __init__(self, name, rows):
        super().__init__(rows)
        self.name = name

    def find_one(self, query, *, sort, projection):
        return {"created_at": NOW}

    def count_documents(self, query):
        return len(self.rows)


class FakeDatabase:
    def __init__(self, rows_by_name):
        self.rows_by_name = rows_by_name

    def __getitem__(self, name):
        return FakeCollection(name, self.rows_by_name.get(name, []))


def _settings():
    return SimpleNamespace(
        project_id="ai26",
        mongodb_uri="mongodb://unused",
        mongodb_database="laclaugpt",
        demo_mode=False,
        expected_mongodb_collection="ai26__analysis_results",
        distributed_namespace=SimpleNamespace(mongo_collection=lambda kind: f"ai26__{kind}"),
    )


def test_snapshot_reports_documents_and_joins_the_current_analysis(monkeypatch):
    duplicated = [
        row("https://example.test/a", NOW - timedelta(hours=6), "a-old", text="stale reading"),
        row("https://example.test/a", NOW, "a-new", text="current reading"),
        row("https://example.test/b", NOW, "b-only", text="only reading"),
    ]
    database = FakeDatabase(
        {
            "ai26__records": [
                {"source_url": "https://example.test/a", "record_id": "a"},
                {"source_url": "https://example.test/b", "record_id": "b"},
            ],
            "ai26__analysis_results": duplicated,
            "ai26__processing": [],
        }
    )

    class FakeClient:
        def __getitem__(self, name):
            return database

        def close(self):
            pass

    monkeypatch.setattr(ai26_database, "_mongo_client", lambda settings: FakeClient())

    snapshot = ai26_database.load_ai26_snapshot(_settings())  # type: ignore[arg-type]

    # Two documents, three rows: the count must be the denominator, not the row total.
    assert snapshot.counts["analyzed"] == 2
    assert len(snapshot.frame) == 2, "one row per record, not one per result row"

    texts = snapshot.frame.set_index("source_url")["source_text"].to_dict()
    assert texts["https://example.test/a"] == "current reading", "the superseded row must not win"
    assert texts["https://example.test/b"] == "only reading"

    # The selection is visible on the row it produced, so a reader can see it was not a raw dump.
    selection = snapshot.frame.set_index("source_url")["raw_record"].to_dict()[
        "https://example.test/a"
    ]["selection"]
    assert selection["policy"] == SELECTION_POLICY
    assert selection["superseded_count"] == 1
