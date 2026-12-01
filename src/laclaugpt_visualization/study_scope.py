"""Study/cohort views over one corpus, with access filtering applied first (#406).

LaclauGPT runs several projects at once (#140). A visualization therefore has to answer a question
the AI26-only dashboard never had to ask: *which records belong to the view being drawn, and does
the viewer have any right to see them?* This module is that decision, kept as pure functions so the
dashboard cannot invent its own answer and the tests can cover it without a browser.

Four rules, in the order that matters:

1. **Authorization precedes project filtering.** A record the viewer may not see is removed before
   any study logic runs; otherwise a union view would disclose the existence or size of restricted
   material through a denominator.
2. **Membership is a verdict, not a keyword.** ``yes`` includes; ``no``, ``uncertain`` and
   ``not_assessed`` are reported but never silently treated as membership. A record with no
   membership row for a requested study is **unknown**, which is a state, not a negative.
3. **One record, one row.** Views are counted by distinct ``source_url``: a record that belongs to
   both studies appears once in the union, and repeated discovery events do not multiply it.
4. **Denominators are stated.** Every result carries the counts a reader needs to interpret it:
   how many records were total, authorized, in scope, excluded by access, and unknown.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

#: Verdicts that count as membership. Everything else is visible but out of scope.
MEMBER_VERDICTS = ("yes",)

#: Verdicts a membership row may carry. Unknown strings are refused rather than guessed.
KNOWN_VERDICTS = ("yes", "no", "uncertain", "not_assessed")

#: Studies that are historical or restricted and must never appear in a public demo view.
HISTORICAL_STUDIES = ("ep24",)

ScopeMode = Literal["union", "intersection", "single"]


class StudyScopeError(ValueError):
    """A scope selection is ambiguous, unauthorised or malformed."""


@dataclass(frozen=True)
class ScopeResult:
    """The rows a view may draw, plus the counts that make the view interpretable."""

    records: pd.DataFrame
    memberships: pd.DataFrame
    denominators: dict[str, int]
    unknown_sources: list[str] = field(default_factory=list)
    excluded_by_access: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return self.records.empty


def _normalise_verdict(value: object) -> str:
    verdict = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if verdict not in KNOWN_VERDICTS:
        raise StudyScopeError(f"unknown membership verdict: {value!r}")
    return verdict


def normalise_memberships(memberships: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalise a membership frame.

    Expected columns: ``source_url``, ``study_id``, ``verdict``; optional ``final`` (bool),
    ``policy_version`` and ``evidence_ids``. Missing columns are refused, because a frame without a
    verdict column would make every record look unknown for the wrong reason.
    """
    required = {"source_url", "study_id", "verdict"}
    missing = required - set(memberships.columns)
    if missing:
        raise StudyScopeError(
            f"membership frame is missing column(s): {', '.join(sorted(missing))}"
        )
    frame = memberships.copy()
    frame["source_url"] = frame["source_url"].astype(str)
    frame["study_id"] = frame["study_id"].astype(str).str.strip().str.lower()
    frame["verdict"] = frame["verdict"].map(_normalise_verdict)
    if "final" in frame.columns:
        frame["final"] = frame["final"].astype(bool)
    else:
        frame["final"] = False
    return frame


def _authorised(frame: pd.DataFrame, authorized: set[str] | None) -> tuple[pd.DataFrame, list[str]]:
    """Apply access filtering before anything else and report what it removed."""
    if authorized is None:
        return frame, []
    allowed = {str(source) for source in authorized}
    mask = frame["source_url"].isin(sorted(allowed))
    removed = sorted(set(frame.loc[~mask, "source_url"].astype(str)))
    return frame.loc[mask].copy(), removed


def select_scope(
    records: pd.DataFrame,
    memberships: pd.DataFrame,
    *,
    studies: Sequence[str],
    mode: ScopeMode = "single",
    authorized: set[str] | None = None,
    allow_historical: bool = False,
    source_column: str = "source_url",
) -> ScopeResult:
    """Project ``records`` onto the study combination the viewer asked for.

    ``studies`` is the selection: one id for ``mode="single"``, two or more for ``"union"`` or
    ``"intersection"``. ``authorized`` is the set of source URLs the viewer may see; pass ``None``
    only when the caller has already established unrestricted access.
    """
    if not studies:
        raise StudyScopeError("select_scope needs at least one study")
    wanted = [str(study).strip().lower() for study in studies]
    if mode == "single" and len(wanted) != 1:
        raise StudyScopeError("mode='single' takes exactly one study")
    if mode in ("union", "intersection") and len(wanted) < 2:
        raise StudyScopeError(f"mode={mode!r} takes at least two studies")

    forbidden = [study for study in wanted if study in HISTORICAL_STUDIES and not allow_historical]
    if forbidden:
        raise StudyScopeError(
            f"historical study {forbidden[0]!r} is not available in this view; "
            "restricted material is never merged into a public projection"
        )

    if source_column not in records.columns:
        raise StudyScopeError(f"records frame has no {source_column!r} column")

    frame = records.copy()
    frame[source_column] = frame[source_column].astype(str)
    # Rule 1: access first. A restricted record must not influence any later count.
    frame, excluded = _authorised(frame, authorized)
    authorized_total = len(frame)

    membership = normalise_memberships(memberships)
    membership = membership.loc[membership["study_id"].isin(wanted)].copy()
    membership = membership.loc[membership["source_url"].isin(sorted(set(frame[source_column])))]

    membership["is_member"] = membership["verdict"].isin(MEMBER_VERDICTS)
    per_source = membership.groupby("source_url", as_index=False).agg(
        member_studies=("study_id", lambda values: frozenset(values)),
        is_member=("is_member", "any"),
    )
    member_studies = {
        row.source_url: frozenset(
            membership.loc[
                (membership["source_url"] == row.source_url) & membership["is_member"], "study_id"
            ]
        )
        for row in per_source.itertuples()
    }

    if mode == "single":
        in_scope = {url for url, members in member_studies.items() if wanted[0] in members}
    elif mode == "union":
        in_scope = {url for url, members in member_studies.items() if members}
    else:  # intersection
        in_scope = {url for url, members in member_studies.items() if set(wanted) <= members}

    selected = frame.loc[frame[source_column].isin(sorted(in_scope))].drop_duplicates(
        subset=[source_column]
    )

    # Rule 2: unknown means "no membership row at all", never "no".
    seen_sources = set(membership["source_url"])
    unknown = sorted(set(frame[source_column]) - seen_sources)

    denominators = {
        "records_total": len(records),
        "records_authorized": int(authorized_total),
        "records_in_scope": len(selected),
        "records_excluded_by_access": len(set(excluded)),
        "records_unknown_membership": len(unknown),
        "studies_selected": len(wanted),
    }
    for study in wanted:
        denominators[f"records_member_{study}"] = int(
            sum(1 for members in member_studies.values() if study in members)
        )

    return ScopeResult(
        records=selected.reset_index(drop=True),
        memberships=membership.reset_index(drop=True),
        denominators=denominators,
        unknown_sources=unknown,
        excluded_by_access=excluded,
    )


def scoped_records(
    frame: pd.DataFrame, sources: set[str], *, source_column: str = "source_url"
) -> pd.DataFrame:
    """Keep only rows whose source is in the view. Used for statements and question results."""
    if source_column not in frame.columns:
        return frame.iloc[0:0].copy()
    return frame.loc[frame[source_column].astype(str).isin([str(s) for s in sources])].copy()


def scoped_edges(
    edges: pd.DataFrame, sources: set[str], *, source_column: str = "source_url"
) -> pd.DataFrame:
    """Drop edges that touch a record outside the view.

    A network drawn for a union view must not leak the existence of an out-of-scope statement as an
    edge endpoint — the edge is evidence about two documents, so both ends have to be in scope.
    """
    if edges.empty:
        return edges.copy()
    if source_column in edges.columns:
        return edges.loc[edges[source_column].astype(str).isin([str(s) for s in sources])].copy()
    # Edge frames that instead name endpoints get both ends checked.
    for column in ("source_url_a", "source_url_b"):
        if column not in edges.columns:
            return edges.copy()
    allowed = [str(source) for source in sources]
    mask = edges["source_url_a"].astype(str).isin(allowed) & edges["source_url_b"].astype(str).isin(
        allowed
    )
    return edges.loc[mask].copy()


def available_scopes(memberships: pd.DataFrame, *, allow_historical: bool = False) -> list[str]:
    """The study ids present in the membership data, for an opt-in selector."""
    if memberships.empty or "study_id" not in memberships.columns:
        return []
    studies = sorted({str(value).strip().lower() for value in memberships["study_id"].dropna()})
    if not allow_historical:
        studies = [study for study in studies if study not in HISTORICAL_STUDIES]
    return studies
