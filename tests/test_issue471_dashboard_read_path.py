"""Issue #471: the AI26 dashboard read-path join must not starve recent results.

Root cause (private dashboard, ``ai26_database.load_ai26_snapshot``): the record window is
the newest N by ``_id``, but the analysis window was an *independent* ``select_current_results
(limit=N)`` whose aggregation groups by ``source_url``, sorts alphabetically, and *then*
limits. A current result whose URL sorts after that window therefore never reached the join,
and the record rendered ``collection-only`` even though ``select_current_results`` for that
exact identity returned a filled result.

The fix reads the record window first and passes its identities as ``source_urls`` so the
analysis window is exactly the displayed records. This test pins that behaviour: >N analysed
source_urls whose newest-by-created_at sorts after the limit window must appear in the
snapshot with analysis content.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from laclaugpt_visualization import ai26_database
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.result_selection import normalize_timestamp

NOW = datetime(2026, 12, 14, 3, 0, tzinfo=UTC)

# Alphabetically first sources that would occupy the alphabetical limit window if the
# analysis window were loaded independently.
_ALPHA_EARLY = ["https://a.example.test/1", "https://b.example.test/1"]
# The sources actually in the newest record window (newest first by _id).
_RECORD_WINDOW = [
    "https://e.example.test/1",
    "https://d.example.test/1",
    "https://c.example.test/1",
]
# Target of the acceptance fixture: analysed, newest by created_at, but sorts AFTER the
# early alphabetical window.
_TARGET = "https://e.example.test/1"


def _as_row(source_url: str, created_at: datetime, *, analyzed: bool = True) -> dict:
    row = {
        "_id": f"id-{source_url.rsplit('/', 1)[-1]}",
        "project_id": "ai26",
        "source_url": source_url,
        "created_at": created_at,
    }
    if analyzed:
        row["analysis"] = {
            "status": "analyzed",
            "summary": f"Summary for {source_url}",
            "signifiers": ["ai-safety"],
        }
    return row


class PipelineEmulator:
    """In-memory emulation of the real aggregation pipeline used by ``build_pipeline``.

    The emulation is intentionally behavioural, not a generic Mongo interpreter: it applies
    match/group/sort/limit exactly where the real pipeline does, so a regression to an
    alphabetically-limited analysis window fails this test.
    """

    def __init__(self, rows: list[dict]) -> None:
        self.rows = list(rows)

    def run(self, pipeline: list[dict]) -> list[dict]:
        rows = list(self.rows)
        # $match: project_id and optional source_url $in / run_id.
        match: dict = {}
        for stage in pipeline:
            if "$match" not in stage:
                continue
            match.update(stage["$match"])
        if "project_id" in match:
            rows = [r for r in rows if r.get("project_id") == match["project_id"]]
        if "run_id" in match:
            rows = [r for r in rows if r.get("run_id") == match["run_id"]]
        if isinstance(match.get("source_url"), dict) and "$in" in match["source_url"]:
            allowed = set(match["source_url"]["$in"])
            rows = [r for r in rows if r.get("source_url") in allowed]

        # $sort by selection timestamp desc then _id desc (newest first per source).
        rows.sort(
            key=lambda r: (
                normalize_timestamp(r.get("created_at")) or datetime.min.replace(tzinfo=UTC),
                str(r.get("_id") or ""),
            ),
            reverse=True,
        )

        # $group by source_url keeping the newest row ($first after the desc sort).
        grouped: dict[str, dict] = {}
        for row in rows:
            grouped.setdefault(row.get("source_url") or f"_id:{row.get('_id')}", dict(row))

        # $sort by source_url ascending, then optional $limit.
        selected = sorted(grouped.values(), key=lambda r: r.get("source_url") or "")
        for stage in pipeline:
            if "$limit" in stage:
                selected = selected[: stage["$limit"]]
        return selected


class Collection:
    def __init__(self, name: str, rows: list[dict]) -> None:
        self.name = name
        self.rows = rows

    def find(self, query):
        assert query.get("project_id") == "ai26"
        return _Cursor(sorted(self.rows, key=lambda r: str(r.get("_id") or ""), reverse=True))

    def aggregate(self, pipeline, **kwargs):
        if any("$count" in stage for stage in pipeline):
            return [
                {"documents": len({r.get("source_url") for r in self.rows if r.get("source_url")})}
            ]
        return PipelineEmulator(self.rows).run(pipeline)

    def count_documents(self, query):
        assert query.get("project_id") == "ai26"
        return len(self.rows)

    def find_one(self, query, *, sort, projection):
        assert query.get("project_id") == "ai26"
        candidates = [r for r in self.rows if r.get("created_at") is not None]
        return max(candidates, key=lambda r: r["created_at"], default=None)


class _Cursor:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.limited = None

    def sort(self, *args, **kwargs):
        return self

    def limit(self, number):
        return _Cursor(self.rows[:number])

    def __iter__(self):
        return iter(self.rows)


class _DB:
    def __init__(self, collections: dict[str, Collection]) -> None:
        self.collections = collections

    def __getitem__(self, name: str) -> Collection:
        return self.collections[name]


class _Client:
    def __init__(self, collections: dict[str, Collection]) -> None:
        self._db = _DB(collections)

    def __getitem__(self, name: str) -> _DB:
        return self._db

    def close(self):
        pass


def _snapshot(monkeypatch, *, limit: int | None = None) -> ai26_database.LiveSnapshot:
    # 5 analysed sources (>N for N=3); newest by created_at is the target, which sorts
    # alphabetically LAST, i.e. after the early-limited window.
    analysed_rows = [
        _as_row("https://a.example.test/1", NOW - timedelta(hours=5)),
        _as_row("https://b.example.test/1", NOW - timedelta(hours=4)),
        _as_row("https://c.example.test/1", NOW - timedelta(hours=3)),
        _as_row("https://d.example.test/1", NOW - timedelta(hours=2)),
        _as_row("https://e.example.test/1", NOW - timedelta(hours=1)),
    ]
    record_rows = [_as_row(url, NOW - timedelta(hours=1), analyzed=False) for url in _RECORD_WINDOW]
    collections = {
        "ai26__records": Collection("ai26__records", record_rows),
        "ai26__analysis_results": Collection("ai26__analysis_results", analysed_rows),
        "ai26__processing": Collection("ai26__processing", []),
    }
    monkeypatch.setattr(ai26_database, "_mongo_client", lambda settings: _Client(collections))
    cfg = Settings(_env_file=None, project_id="ai26", mongodb_uri="mongodb://example.invalid")
    return ai26_database.load_ai26_snapshot(cfg, limit=limit)


def test_issue471_post_limit_analyzed_source_renders_analyzed(monkeypatch) -> None:
    """A current result whose URL sorts after the analysis-limit window must render analyzed.

    Regression against the pre-fix read path: with >N analysed source_urls and the newest one
    sorting alphabetically after the early window, the target previously rendered
    ``collection-only`` even though ``select_current_results`` for its exact identity returned a
    filled result.
    """
    snapshot = _snapshot(monkeypatch, limit=3)

    frames = snapshot.frame[snapshot.frame["source_url"] == _TARGET]
    assert len(frames) == 1
    row = frames.iloc[0]
    assert row["analysis_status"] == "analyzed", "target must not render collection-only"
    assert row["summary"] == f"Summary for {_TARGET}"

    # The other record-window sources are also analysed and present.
    for url in ("https://d.example.test/1", "https://c.example.test/1"):
        assert (snapshot.frame["source_url"] == url).any()
        assert (
            snapshot.frame.loc[snapshot.frame["source_url"] == url, "analysis_status"].iloc[0]
            == "analyzed"
        )


def test_issue471_analysis_window_matches_record_window_counts(monkeypatch) -> None:
    """The displayed frame must not silently lose the alphabetically-latest source."""
    snapshot = _snapshot(monkeypatch, limit=3)

    urls = set(snapshot.frame["source_url"].tolist())
    assert _TARGET in urls
    assert urls >= set(_RECORD_WINDOW)


def test_issue471_without_limit_keeps_all_analysed_sources(monkeypatch) -> None:
    """Unbounded read keeps every analysed source visible (no regression on full export)."""
    snapshot = _snapshot(monkeypatch, limit=None)

    urls = set(snapshot.frame["source_url"].tolist())
    assert {"https://a.example.test/1", "https://b.example.test/1", _TARGET} <= urls
