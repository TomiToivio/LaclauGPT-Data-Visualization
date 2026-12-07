"""Read-side selection of one current analysis result per source (#757, visualization half).

The Analysis store appends a re-analysis under a new idempotency key when generation settings change,
so a result *row* is not a *document*. The dashboard and the public bundle used to read raw rows: the
"analysed" count was a row count (28% high on the live store) and the record/analysis join kept
whichever row happened to be visited last, which sorted newest-first means the **oldest** result.

This module is the visualization-side counterpart of
``laclaugpt_data_analysis.result_selection`` and deliberately keeps the same policy name and tie-break,
so the two halves of the pipeline cannot drift silently. It is read-only: nothing is written, marked or
migrated.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

SELECTION_POLICY = "newest_per_source_url"
SELECTION_TS = "_selection_ts"
SELECTED_BY = "created_at_then_id"


def normalize_timestamp(value: Any) -> datetime | None:
    """Return a timezone-aware timestamp for BSON dates, epoch seconds/milliseconds or ISO text."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
        if number <= 0:
            return None
        # Rows written before #504 carry epoch seconds; milliseconds are recognisable by magnitude.
        if abs(number) > 100_000_000_000:
            number /= 1000
        try:
            return datetime.fromtimestamp(number, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and value.strip():
        text = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def _object_id_time(value: Any) -> datetime | None:
    generated = getattr(value, "generation_time", None)
    if isinstance(generated, datetime):
        return generated if generated.tzinfo else generated.replace(tzinfo=UTC)
    return None


def _row_sort_key(row: Mapping[str, Any]) -> tuple[datetime, str]:
    timestamp = normalize_timestamp(row.get("created_at")) or _object_id_time(row.get("_id"))
    # Rows with no usable time sort last rather than winning by accident; the id breaks ties
    # deterministically (ObjectId hex is chronological, synthetic ids are stable strings).
    return (timestamp or datetime.min.replace(tzinfo=UTC), str(row.get("_id") or ""))


def _timestamp_expression(field: str) -> dict[str, Any]:
    """Mongo expression converting BSON dates, epoch numbers and ISO strings to one comparable date."""
    raw = f"${field}"
    return {
        "$let": {
            "vars": {"raw": raw},
            "in": {
                "$switch": {
                    "branches": [
                        {"case": {"$eq": [{"$type": "$$raw"}, "date"]}, "then": "$$raw"},
                        {
                            "case": {
                                "$in": [
                                    {"$type": "$$raw"},
                                    ["int", "long", "double", "decimal"],
                                ]
                            },
                            "then": {
                                "$toDate": {
                                    "$cond": [
                                        {"$gt": [{"$abs": "$$raw"}, 100_000_000_000]},
                                        "$$raw",
                                        {"$multiply": ["$$raw", 1000]},
                                    ]
                                }
                            },
                        },
                        {
                            "case": {"$eq": [{"$type": "$$raw"}, "string"]},
                            "then": {
                                "$convert": {
                                    "input": "$$raw",
                                    "to": "date",
                                    "onError": None,
                                    "onNull": None,
                                }
                            },
                        },
                    ],
                    "default": None,
                }
            },
        }
    }


def build_pipeline(
    *,
    project_id: str,
    run_id: str | None = None,
    source_urls: Sequence[str] | None = None,
    limit: int | None = None,
    projection: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Aggregation returning one current row per ``source_url``, newest first-per-source."""
    match: dict[str, Any] = {"project_id": project_id}
    if run_id:
        match["run_id"] = run_id
    if source_urls:
        match["source_url"] = {"$in": list(source_urls)}
    pipeline: list[dict[str, Any]] = [{"$match": match}]
    if projection:
        fields = dict(projection)
        fields.setdefault("source_url", 1)
        fields.setdefault("created_at", 1)
        fields.setdefault("_id", 1)
        pipeline.append({"$project": fields})
    pipeline.extend(
        [
            {"$addFields": {SELECTION_TS: _timestamp_expression("created_at")}},
            {"$sort": {SELECTION_TS: -1, "_id": -1}},
            {
                "$group": {
                    "_id": "$source_url",
                    "count": {"$sum": 1},
                    "doc": {"$first": "$$ROOT"},
                }
            },
            {
                "$replaceRoot": {
                    "newRoot": {
                        "$mergeObjects": [
                            "$doc",
                            {
                                "selection": {
                                    "policy": SELECTION_POLICY,
                                    "is_current": True,
                                    "superseded_count": {"$subtract": ["$count", 1]},
                                    "selected_by": SELECTED_BY,
                                }
                            },
                        ]
                    }
                }
            },
            {"$sort": {"source_url": 1}},
        ]
    )
    if limit:
        pipeline.append({"$limit": limit})
    return pipeline


def _aggregate_or_find(
    collection: Any, pipeline: list[dict[str, Any]], match: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Run the aggregation, or read raw rows from a collection that only offers ``find``.

    pymongo always has ``aggregate``; the fallback exists for the in-memory collections used by the
    dashboard tests and for local frame-backed readers. The policy is identical either way, because
    :func:`_choose_current` re-applies it in Python.
    """
    aggregate = getattr(collection, "aggregate", None)
    if callable(aggregate):
        return list(aggregate(pipeline, allowDiskUse=True))
    finder = getattr(collection, "find", None)
    if not callable(finder):
        raise TypeError("collection supports neither aggregate() nor find()")
    return list(finder(dict(match)))


def _source_url(row: Mapping[str, Any]) -> str:
    value = row.get("source_url")
    if not value:
        result = row.get("result")
        if isinstance(result, Mapping):
            value = result.get("source_url")
    return str(value or "").strip()


def _choose_current(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Apply the same policy in Python, so a fake or in-memory cursor is selected correctly too.

    A row with no source identity is kept under its own ``_id`` rather than being grouped with every
    other unidentified row: collapsing distinct documents into one would be a worse defect than the
    duplication this module exists to fix.
    """
    newest: dict[str, Mapping[str, Any]] = {}
    counts: dict[str, int] = {}
    for row in rows:
        source = _source_url(row)
        key = source or f"_id:{row.get('_id')}"
        counts[key] = counts.get(key, 0) + 1
        selection = row.get("selection")
        if isinstance(selection, Mapping):
            hint = int(selection.get("superseded_count", 0) or 0) + 1
            counts[key] = max(counts[key], hint)
        current = newest.get(key)
        if current is None or _row_sort_key(row) > _row_sort_key(current):
            newest[key] = row

    selected: list[dict[str, Any]] = []
    for key in sorted(newest):
        row = dict(newest[key])
        row["selection"] = {
            "policy": SELECTION_POLICY,
            "is_current": True,
            "superseded_count": max(counts[key] - 1, 0),
            "selected_by": SELECTED_BY,
        }
        selected.append(row)
    return selected


def select_current_results(
    collection: Any,
    *,
    project_id: str,
    run_id: str | None = None,
    source_urls: Sequence[str] | None = None,
    limit: int | None = None,
    projection: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return one current result per ``source_url``; never write or mark stored rows."""
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    pipeline = build_pipeline(
        project_id=project_id,
        run_id=run_id,
        source_urls=source_urls,
        limit=limit,
        projection=projection,
    )
    match: dict[str, Any] = {"project_id": project_id}
    if run_id:
        match["run_id"] = run_id
    if source_urls:
        match["source_url"] = {"$in": list(source_urls)}
    return _choose_current(_aggregate_or_find(collection, pipeline, match))


def count_current_results(collection: Any, *, project_id: str, run_id: str | None = None) -> int:
    """Number of *documents* with a current result — the only correct denominator for AI26 metrics."""
    match: dict[str, Any] = {"project_id": project_id}
    if run_id:
        match["run_id"] = run_id
    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$source_url"}},
        {"$count": "documents"},
    ]
    aggregate = getattr(collection, "aggregate", None)
    if callable(aggregate):
        rows = list(aggregate(pipeline, allowDiskUse=True))
        return int(rows[0]["documents"]) if rows else 0
    return len(
        {
            _source_url(row) or f"_id:{row.get('_id')}"
            for row in _aggregate_or_find(collection, pipeline, match)
        }
    )
