"""Read an AI26 project-scoped snapshot and normalize records for display. No connections at import time."""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.data import normalize_frame
from laclaugpt_visualization.distributed import ProjectNamespace
from laclaugpt_visualization.result_selection import (
    count_current_results,
    select_current_results,
)


def _mongo_client(settings: Settings):
    try:
        from pymongo import MongoClient
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Install laclaugpt-data-visualization[remote] for MongoDB") from exc
    return MongoClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=settings.mongodb_connect_timeout_ms,
        connectTimeoutMS=settings.mongodb_connect_timeout_ms,
        appname="laclaugpt-ai26-dashboard",
    )


AI26_PROJECT_ID = "ai26"


DEFAULT_PAGE_SIZE = 500


MAX_PAGE_SIZE = 5000


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _as_utc_timestamp(value: Any) -> datetime | None:
    """Parse legacy epoch, BSON datetime, and ISO timestamps safely."""
    try:
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            dt = datetime.fromtimestamp(float(value), tz=UTC)
        elif isinstance(value, str) and value.strip():
            dt = datetime.fromisoformat(value.strip())
        else:
            return None
        return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).astimezone(UTC)
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def ai26_namespace(settings: Settings) -> ProjectNamespace:
    if settings.project_id != AI26_PROJECT_ID:
        raise ValueError("AI26 dashboard requires LACLAUGPT_VIS_PROJECT_ID=ai26")
    return settings.distributed_namespace


def ai26_collection_names(settings: Settings) -> dict[str, str]:
    ns = ai26_namespace(settings)
    return {
        "records": ns.mongo_collection("records"),
        "processing": ns.mongo_collection("processing"),  # Legacy diagnostics only.
        "analyzed": settings.expected_mongodb_collection,
        "relations": ns.mongo_collection("relations"),
        "reviews": ns.mongo_collection("reviews"),
        "runs": ns.mongo_collection("runs"),
    }


def _first(record: Mapping[str, Any], names: Iterable[str]) -> Any:
    for name in names:
        value = record.get(name)
        if value not in (None, ""):
            return value
    return None


def _identity(record: Mapping[str, Any]) -> str:
    return str(
        _first(record, ("source_url", "source_record_id", "record_id", "canonical_id", "_id")) or ""
    )


def _merge_record(base: Mapping[str, Any], analysis: Mapping[str, Any] | None) -> dict[str, Any]:
    """Join source/result views without flattening list-valued scientific fields."""
    merged = dict(base)
    if analysis:
        for key, value in analysis.items():
            if key == "_id":
                continue
            if key in {"source", "record", "collected_record"} and isinstance(value, Mapping):
                for nested_key, nested_value in value.items():
                    merged.setdefault(nested_key, nested_value)
            else:
                merged[key] = value
    merged.setdefault("source_url", _identity(base) or _identity(analysis or {}))
    return merged


@dataclass(frozen=True, slots=True)
class LiveSnapshot:
    """Loaded view and project-wide storage counts; page size is not corpus size."""

    frame: pd.DataFrame
    counts: Mapping[str, int]
    failures: tuple[Mapping[str, Any], ...]
    loaded_at: str
    newest_analyzed_at: str | None
    analyzed_age_hours: float | None
    query_ms: int
    page_size: int


#: Unified topical tags (#324). A view shows one tag at a time, as the owner's export rule requires: a
#: pooled view mixes denominators nobody can state, and a multi-tagged record would be counted in several.
VALID_TAGS: tuple[str, ...] = ("AI", "HU", "BR", "KE", "VE", "FI", "EU")


def tag_query(tag: str | None) -> dict[str, str]:
    """The query fragment for one tag, or an empty mapping for the untagged project view.

    Kept separate and pure so the rule is testable without a database, and so the same fragment cannot drift
    between the record read and the counts that accompany it.
    """
    if tag is None:
        return {}
    if tag not in VALID_TAGS:
        raise ValueError(f"unknown tag {tag!r}; expected one of {', '.join(VALID_TAGS)}")
    return {"tags": tag}


def load_ai26_snapshot(
    settings: Settings, *, limit: int | None = DEFAULT_PAGE_SIZE, tag: str | None = None
) -> LiveSnapshot:
    """Read a bounded project-scoped snapshot using canonical durable analysis results."""
    if not settings.mongodb_uri:
        raise RuntimeError("AI26 dashboard requires a private MongoDB URI")
    limit = max(1, min(int(limit), MAX_PAGE_SIZE)) if limit is not None else None
    names = ai26_collection_names(settings)
    query = {"project_id": AI26_PROJECT_ID, **tag_query(tag)}
    started = time.perf_counter()
    client = _mongo_client(settings)
    try:
        db = client[settings.mongodb_database]

        def read(name: str):
            cursor = db[names[name]].find(query).sort("_id", -1)
            return list(cursor.limit(limit)) if limit is not None else list(cursor)

        records = read("records")
        # #471: bound the analysis window to the identities of the loaded records, not to an
        # independent alphabetical-first limit. The analysis aggregation groups by source_url
        # and then sorts alphabetically before $limit, so a fresh result whose URL sorts after
        # the window previously rendered collection-only even though it was current. Reading
        # the record window first and passing its identities makes the analysis window exactly
        # the displayed records. #757: one current result per source identity before joining;
        # count documents, not rows, or every AI26 denominator is inflated by re-analyses.
        # Unbounded reads keep the old all-visible behaviour: orphan analyses (records not yet
        # present in the record store) must not be dropped silently.
        identities = None
        if limit is not None:
            identities = [identity for record in records if (identity := _identity(record))]
        analyses = select_current_results(
            db[names["analyzed"]],
            project_id=AI26_PROJECT_ID,
            source_urls=identities,
            limit=limit,
        )
        # Public credentials need no access to operational collections.
        processing = [] if settings.demo_mode else read("processing")
        counts = {
            "records": db[names["records"]].count_documents(query),
            "analyzed": count_current_results(db[names["analyzed"]], project_id=AI26_PROJECT_ID),
            "processing": 0
            if settings.demo_mode
            else db[names["processing"]].count_documents(query),
        }
        newest_analyzed = db[names["analyzed"]].find_one(
            {**query, "created_at": {"$exists": True, "$ne": None}},
            sort=[("created_at", -1)],
            projection={"created_at": 1},
        )
    finally:
        client.close()

    # One current result per identity now, so the join is unambiguous; analyses with no matching
    # source remain visible rather than being dropped silently.
    analysis_by_id = {}
    for analysis in analyses:
        identity = _identity(analysis)
        if identity and identity not in analysis_by_id:
            analysis_by_id[identity] = analysis

    merged = []
    known = set()
    for record in records:
        identity = _identity(record)
        merged.append(_merge_record(record, analysis_by_id.get(identity)))
        if identity:
            known.add(identity)

    for analysis in analyses:
        if _identity(analysis) not in known:
            merged.append(_merge_record({}, analysis))
    failures = tuple(
        item
        for item in processing
        if str(_first(item, ("status", "state", "task_status")) or "").lower()
        in {"failed", "error", "dead_letter", "dead-letter"}
    )
    # MongoDB compares BSON types before values: mixed legacy epoch floats
    # and BSON datetimes cannot be ordered reliably by one created_at sort.
    # Supplement the queried newest row with the bounded analysis window.
    candidates = [newest_analyzed.get("created_at")] if newest_analyzed else []
    candidates.extend(row.get("created_at") for row in analyses)
    valid = [dt for value in candidates if (dt := _as_utc_timestamp(value)) is not None]
    newest = max(valid, default=None)
    newest_analyzed_at = newest.isoformat() if newest else None
    analyzed_age_hours = (
        max(0.0, (datetime.now(UTC) - newest).total_seconds() / 3600)
        if newest is not None
        else None
    )

    return LiveSnapshot(
        frame=normalize_frame(pd.DataFrame(merged)),
        counts=counts,
        failures=failures,
        loaded_at=_now(),
        newest_analyzed_at=newest_analyzed_at,
        analyzed_age_hours=analyzed_age_hours,
        query_ms=int((time.perf_counter() - started) * 1000),
        page_size=limit if limit is not None else len(merged),
    )
