"""Read Analysis's deterministic trend payload, and refuse to over-read it (#384).

Analysis owns the arithmetic (`agent_trends`, issue #602) and publishes a comparison with a
`verdict`. This module is the Visualization side of that contract, and it exists for one reason:
**the verdict must constrain what a page says.** A dashboard that prints "AI rose 9.8 points" next
to a `coverage_confounded` verdict turns a warning into a finding — the exact failure the upstream
author built the verdict to prevent.

The payload is read from a file (or a dict in tests); nothing here queries MongoDB, calls a model
or writes. Unknown verdicts and unknown per-label statuses are refused rather than displayed,
because a newer Analysis that adds a verdict must fail loudly here instead of silently rendering a
sentence whose caveat no longer applies.

Typical use::

    report = parse_trend_report(json.loads(path.read_text()))
    st.caption(headline(report))          # verdict-constrained
    st.dataframe(table_rows(report))      # deterministic numbers, as published
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Verdicts Analysis may publish. Adding one is a contract change on both sides.
TREND_VERDICTS: frozenset[str] = frozenset(
    {"comparable", "coverage_confounded", "sparse", "insufficient_history"}
)

#: Per-label statuses.
LABEL_STATUSES: frozenset[str] = frozenset(
    {"rising", "declining", "stable", "insufficient_support"}
)


class TrendReportError(ValueError):
    """The payload is not a trend report this build understands. Refuse it, do not guess."""


@dataclass(frozen=True, slots=True)
class Window:
    start: str
    end: str
    records: int
    records_per_day: float


@dataclass(frozen=True, slots=True)
class LabelRow:
    label: str
    current_count: int
    baseline_count: int
    current_share: float
    baseline_share: float
    share_change: float
    status: str
    note: str


@dataclass(frozen=True, slots=True)
class TrendReport:
    verdict: str
    current: Window
    baseline: Window
    labels: tuple[LabelRow, ...]
    warnings: tuple[str, ...]


def _window(value: Any, name: str) -> Window:
    if not isinstance(value, dict):
        raise TrendReportError(f"{name} window is missing or not an object")
    try:
        return Window(
            start=str(value["start"]),
            end=str(value["end"]),
            records=int(value["records"]),
            records_per_day=float(value["records_per_day"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise TrendReportError(f"{name} window is incomplete") from exc


def parse_trend_report(payload: dict[str, Any]) -> TrendReport:
    """Validate Analysis's payload, or raise :class:`TrendReportError`."""
    if not isinstance(payload, dict):
        raise TrendReportError("trend payload must be an object")

    verdict = str(payload.get("verdict") or "")
    if verdict not in TREND_VERDICTS:
        raise TrendReportError(
            f"unknown trend verdict {verdict!r}; this build understands "
            f"{sorted(TREND_VERDICTS)}. Do not render a caveat that may no longer apply."
        )

    windows = payload.get("windows")
    if not isinstance(windows, dict):
        raise TrendReportError("windows are missing")
    current = _window(windows.get("current"), "current")
    baseline = _window(windows.get("baseline"), "baseline")

    raw_labels = payload.get("labels")
    if raw_labels is None:
        raw_labels = []
    if not isinstance(raw_labels, list):
        raise TrendReportError("labels must be a list")

    labels: list[LabelRow] = []
    for item in raw_labels:
        if not isinstance(item, dict):
            raise TrendReportError("a label row is not an object")
        status = str(item.get("status") or "")
        if status not in LABEL_STATUSES:
            raise TrendReportError(f"unknown label status {status!r}")
        try:
            labels.append(
                LabelRow(
                    label=str(item["label"]),
                    current_count=int(item["current_count"]),
                    baseline_count=int(item["baseline_count"]),
                    current_share=float(item["current_share"]),
                    baseline_share=float(item["baseline_share"]),
                    share_change=float(item["share_change"]),
                    status=status,
                    note=str(item.get("note") or ""),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise TrendReportError("a label row is incomplete") from exc

    warnings = payload.get("warnings") or []
    if not isinstance(warnings, list):
        raise TrendReportError("warnings must be a list")

    return TrendReport(
        verdict=verdict,
        current=current,
        baseline=baseline,
        labels=tuple(labels),
        warnings=tuple(str(w) for w in warnings),
    )


def load_trend_report(path: str | Path) -> TrendReport:
    """Read a published trend payload from disk. Never raises anything but TrendReportError."""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrendReportError(f"trend payload is unreadable: {type(exc).__name__}") from exc
    return parse_trend_report(payload)


#: The one sentence a page may print above the numbers, per verdict. Written so that the
#: coverage-confounded case cannot be read as movement even out of context.
_HEADLINES = {
    "comparable": (
        "Collection volume and source mix were stable between the two windows, so share changes "
        "may be described as movement."
    ),
    "coverage_confounded": (
        "Collection coverage changed between the windows. Share changes are reported, but they "
        "are not evidence of discursive movement: read the coverage change first."
    ),
    "sparse": (
        "The current window holds too few records to describe change. Counts are shown; no trend "
        "is claimed."
    ),
    "insufficient_history": (
        "No baseline precedes the current window, so there is nothing to compare against. The "
        "window is shown on its own rather than compared with itself."
    ),
}


def headline(report: TrendReport) -> str:
    """The verdict-constrained sentence for the page."""
    return _HEADLINES[report.verdict]


def table_rows(report: TrendReport) -> list[dict[str, Any]]:
    """Deterministic rows, exactly as published — no recomputation, no ranking by share."""
    return [
        {
            "label": row.label,
            "status": row.status,
            "current": row.current_count,
            "baseline": row.baseline_count,
            "current share": round(row.current_share * 100, 2),
            "baseline share": round(row.baseline_share * 100, 2),
            "change (pts)": round(row.share_change * 100, 2),
            "note": row.note,
        }
        for row in report.labels
    ]


def provenance_line(report: TrendReport) -> str:
    """What a reader needs to date the comparison and see its denominators."""
    return (
        f"current {report.current.start} … {report.current.end} "
        f"({report.current.records} records) · baseline {report.baseline.start} … "
        f"{report.baseline.end} ({report.baseline.records} records)"
    )
