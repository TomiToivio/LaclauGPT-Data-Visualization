"""Validate explicit AI26 retrieval scope without interpreting research data."""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

LIST_FILTERS = frozenset({
    "platforms", "languages", "countries", "formations", "authors",
    "topics", "actors", "empty_signifiers", "arenas",
})
DATE_FILTERS = frozenset({"publication_start", "publication_end_exclusive"})


def normalize_scope(filters):
    """Reject unsupported fields and malformed windows; never widen on error."""
    result = {}
    for key, value in filters.items():
        if key in LIST_FILTERS:
            if not isinstance(value, list) or len(value) > 50 or any(
                not isinstance(item, str) or not item.strip() or len(item) > 200
                for item in value
            ):
                raise ValueError("Invalid research filter")
            if value:
                result[key] = list(dict.fromkeys(item.strip() for item in value))
        elif key in DATE_FILTERS:
            if value is None:
                continue
            if not isinstance(value, str):
                raise ValueError("Invalid publication time")
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                raise ValueError("Publication time must include timezone")
            result[key] = parsed.astimezone(UTC).isoformat()
        else:
            raise ValueError("Unsupported research filter")
    start, end = (result.get("publication_start"), result.get("publication_end_exclusive"))
    if start and end and datetime.fromisoformat(start) >= datetime.fromisoformat(end):
        raise ValueError("Publication dates are reversed")
    return result


def explicit_scope(inherited, *, actors="", formations="", signifiers="", arenas="",
                   start: date | None = None, end: date | None = None):
    """Intersect explicit selections with inherited filters, not silently replace them."""
    result = normalize_scope(inherited)
    for key, raw in (("actors", actors), ("formations", formations),
                     ("empty_signifiers", signifiers), ("arenas", arenas)):
        if raw.strip():
            requested = list(dict.fromkeys(x.strip() for x in raw.split(",") if x.strip()))
            if not requested:
                raise ValueError("Empty selection")
            if key in result:
                requested = [x for x in requested if x in result[key]]
                if not requested:
                    raise ValueError("Selection conflicts with dashboard filter")
            result[key] = requested
    if start:
        value = datetime.combine(start, time.min, UTC).isoformat()
        result["publication_start"] = max(value, result.get("publication_start", value))
    if end:
        value = datetime.combine(end + timedelta(days=1), time.min, UTC).isoformat()
        result["publication_end_exclusive"] = min(
            value, result.get("publication_end_exclusive", value)
        )
    return normalize_scope(result)
