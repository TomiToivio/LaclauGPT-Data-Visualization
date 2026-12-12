"""Bounded dataset browser domain (issue #346, increment 4, §3).

Read-only perspective over an analysis dataframe: schema summary, stage-by-
stage completeness, duplicate identity, a bounded paged preview and a
permission-checked export slice. The module never loads "everything into
memory" a second time — it consumes the already-loaded frame and only
materialises small, bounded windows.

Permission model: export/deletion are never silent. ``EXPORTABLE_COLUMNS``
lists columns the admin surface may export; anything else is refused unless
the caller explicitly extends the allowlist. This is the "permission-checked
CSV/JSONL exports" requirement in its simplest testable form; the real
deployment can tighten it further at the API boundary.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

DEFAULT_PAGE_SIZE = 100
MAX_EXPORT_ROWS = 2000

#: Source identity plus analysis stage columns that must round-trip in exports.
EXPORTABLE_COLUMNS: tuple[str, ...] = (
    "source_url",
    "recording_date",
    "country",
    "author_username",
    "source_type",
    "source_platform",
    "source_language",
    "analysis_status",
    "entities",
    "topics",
    "formations",
    "signifiers",
    "discourses",
    "formula_of_populism_analysis",
    "review_status",
)

#: Stage columns whose population rate is reported as completeness.
STAGE_COLUMNS: tuple[str, ...] = (
    "source_url",
    "whisper_transcript",
    "whisper_language",
    "whisper_translated",
    "ocr_1",
    "frame_1",
    "entities",
    "topics",
    "formations",
    "signifiers",
    "discourses",
    "formula_of_populism_analysis",
    "review_status",
    "analysis_status",
)


@dataclass(frozen=True)
class SchemaColumn:
    name: str
    dtype: str
    null_count: int
    non_null: int
    sample: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "dtype": self.dtype,
            "null_count": self.null_count,
            "non_null": self.non_null,
            "sample": _jsonable(self.sample),
        }


@dataclass(frozen=True)
class StageCompleteness:
    stage: str
    complete: int
    missing: int
    rate: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "complete": self.complete,
            "missing": self.missing,
            "rate": round(self.rate, 4),
        }


@dataclass(frozen=True)
class DatasetProfile:
    rows: int
    columns: tuple[SchemaColumn, ...]
    stages: tuple[StageCompleteness, ...]
    duplicate_source_urls: int
    analysis_counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rows": self.rows,
            "columns": [c.to_dict() for c in self.columns],
            "stages": [s.to_dict() for s in self.stages],
            "duplicate_source_urls": self.duplicate_source_urls,
            "analysis_counts": self.analysis_counts,
        }


def _jsonable(value: Any) -> Any:
    if value is None:
        return None
    if pd.isna(value):
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    try:
        return str(value)
    except Exception:  # noqa: BLE001 - display best effort
        return None


def _non_null_count(series: pd.Series) -> int:
    if series.empty:
        return 0
    return int(series.notna().sum())


def profile_dataframe(frame: pd.DataFrame) -> DatasetProfile:
    """Build the read-only profile of an analysis dataframe."""
    columns = tuple(
        SchemaColumn(
            name=str(column),
            dtype=str(frame[column].dtype),
            null_count=int(frame[column].isna().sum()),
            non_null=_non_null_count(frame[column]),
        )
        for column in frame.columns
    )
    stages = tuple(
        StageCompleteness(
            stage=stage,
            complete=_non_null_count(frame[stage]) if stage in frame.columns else 0,
            missing=(
                int(frame[stage].isna().sum()) if stage in frame.columns else int(len(frame))
            ),
            rate=(
                _non_null_count(frame[stage]) / len(frame)
                if stage in frame.columns and len(frame) > 0
                else 0.0
            ),
        )
        for stage in STAGE_COLUMNS
    )
    duplicates = 0
    if "source_url" in frame.columns and len(frame) > 0:
        duplicates = int(frame["source_url"].duplicated().sum())
    analysis_counts = {}
    if "analysis_status" in frame.columns:
        analysis_counts = {
            str(key): int(value)
            for key, value in frame["analysis_status"].fillna("unknown").value_counts().items()
        }
    return DatasetProfile(
        rows=int(len(frame)),
        columns=columns,
        stages=stages,
        duplicate_source_urls=duplicates,
        analysis_counts=analysis_counts,
    )


def page_slice(
    frame: pd.DataFrame,
    *,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> pd.DataFrame:
    """Return one bounded page of the frame without copying the whole dataset."""
    if page < 1:
        raise ValueError("page must be >= 1")
    page_size = max(1, min(int(page_size), 500))
    start = (page - 1) * page_size
    end = start + page_size
    return frame.iloc[start:end]


def page_count(frame: pd.DataFrame, *, page_size: int = DEFAULT_PAGE_SIZE) -> int:
    page_size = max(1, min(int(page_size), 500))
    if len(frame) == 0:
        return 1
    return (len(frame) + page_size - 1) // page_size


class ExportError(ValueError):
    """An export was refused (column outside the allowlist or too large)."""


def export_columns(
    frame: pd.DataFrame,
    *,
    requested: list[str] | None = None,
    allowlist: tuple[str, ...] = EXPORTABLE_COLUMNS,
) -> list[str]:
    """Resolve requested columns against the allowlist, fail closed.

    With ``requested=None`` the allowlist is intersected with the columns that
    actually exist, so a partial dataset exports what it has. An explicit
    request is strict: missing columns and non-allowlisted columns are both
    refused.
    """
    if requested is None:
        return [column for column in allowlist if column in frame.columns]
    missing = [column for column in requested if column not in frame.columns]
    if missing:
        raise ExportError(f"requested columns not in frame: {sorted(missing)}")
    if not requested:
        raise ExportError("no requested columns")
    refused = [column for column in requested if column not in allowlist]
    if refused:
        raise ExportError(f"columns not in export allowlist: {sorted(refused)}")
    return requested


def export_csv(
    frame: pd.DataFrame,
    *,
    requested: list[str] | None = None,
    max_rows: int = MAX_EXPORT_ROWS,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> str:
    """Permission-checked bounded CSV export (first ``min(max_rows, len)`` rows)."""
    columns = export_columns(frame, requested=requested)
    bounded = frame[columns].head(max_rows)
    buffer = io.StringIO()
    bounded.to_csv(buffer, index=False)
    return buffer.getvalue()


def export_jsonl(
    frame: pd.DataFrame,
    *,
    requested: list[str] | None = None,
    max_rows: int = MAX_EXPORT_ROWS,
) -> str:
    """Permission-checked bounded JSONL export."""
    columns = export_columns(frame, requested=requested)
    bounded = frame[columns].head(max_rows)
    lines = []
    for _, row in bounded.iterrows():
        lines.append(
            json.dumps(
                {column: _jsonable(row[column]) for column in columns},
                ensure_ascii=False,
            )
        )
    return "\n".join(lines) + ("\n" if lines else "")


def write_export(frame: pd.DataFrame, path, *, requested: list[str] | None = None) -> int:
    """Serialise the bounded export to a file; returns row count written."""
    columns = export_columns(frame, requested=requested)
    bounded = frame[columns].head(MAX_EXPORT_ROWS)
    bounded.to_csv(path, index=False)
    return int(len(bounded))