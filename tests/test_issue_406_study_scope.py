"""Study views: one corpus, several projects, no accidental disclosure (#406).

The dashboard used to be AI26-only, so "which records does this view show" had one answer. With
several projects (#140) it has three: the record's membership, the viewer's authorization, and the
study combination requested. These tests fix the order — access first, membership second — and the
accounting that makes a union view honest.

The four acceptance fixtures from the design document are reused throughout:

* ``ai-only``   — international AI regulation, AI26 only
* ``fi-only``   — Finnish housing debate, FI27 only
* ``both``      — Finnish candidate on AI and employment
* ``neither``   — unrelated item
"""

from __future__ import annotations

import pandas as pd
import pytest

from laclaugpt_visualization.study_scope import (
    StudyScopeError,
    available_scopes,
    normalise_memberships,
    scoped_edges,
    scoped_records,
    select_scope,
)

RECORDS = pd.DataFrame(
    {
        "source_url": [
            "https://example.test/ai-only",
            "https://example.test/fi-only",
            "https://example.test/both",
            "https://example.test/neither",
        ],
        "text": ["AI regulation", "housing", "AI and employment", "weather"],
    }
)

MEMBERSHIPS = pd.DataFrame(
    {
        "source_url": [
            "https://example.test/ai-only",
            "https://example.test/fi-only",
            "https://example.test/both",
            "https://example.test/both",
            "https://example.test/neither",
        ],
        "study_id": ["ai26", "fi27", "ai26", "fi27", "ai26"],
        "verdict": ["yes", "yes", "yes", "yes", "no"],
        "final": [True, True, True, True, True],
    }
)


def urls(result) -> set[str]:
    return set(result.records["source_url"])


def test_a_single_study_view_contains_only_its_own_members():
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26"], mode="single")

    assert urls(result) == {"https://example.test/ai-only", "https://example.test/both"}
    assert result.denominators["records_in_scope"] == 2
    assert result.denominators["records_member_ai26"] == 2


def test_a_record_in_both_studies_appears_once_in_the_union():
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26", "fi27"], mode="union")

    assert len(result.records) == 3
    assert result.records["source_url"].is_unique
    assert urls(result) == {
        "https://example.test/ai-only",
        "https://example.test/fi-only",
        "https://example.test/both",
    }


def test_the_intersection_is_the_records_members_of_every_selected_study():
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26", "fi27"], mode="intersection")

    assert urls(result) == {"https://example.test/both"}
    assert result.denominators["records_in_scope"] == 1


def test_a_negative_verdict_is_not_membership_but_is_not_unknown_either():
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26"], mode="single")

    assert "https://example.test/neither" not in urls(result)
    # The record has a verdict, so it is not unknown; it is simply out of scope.
    assert "https://example.test/neither" not in result.unknown_sources


def test_a_record_without_a_verdict_for_the_selected_study_is_unknown():
    """Unknown means "no verdict for this study" — whether the row is absent or belongs elsewhere.

    ``neither`` was assessed and rejected for ai26, so it is **not** unknown; ``fi-only`` was only
    ever assessed for fi27, so an ai26 view genuinely does not know its ai26 verdict.
    """
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26"], mode="single")

    assert result.unknown_sources == ["https://example.test/fi-only"]
    assert result.denominators["records_unknown_membership"] == 1

    # In the union, fi-only has a verdict (for fi27), so it is no longer unknown.
    union = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26", "fi27"], mode="union")
    assert union.unknown_sources == []


def test_a_record_with_no_membership_row_at_all_is_unknown():
    memberships = MEMBERSHIPS.loc[MEMBERSHIPS["source_url"] != "https://example.test/neither"]

    result = select_scope(RECORDS, memberships, studies=["ai26"], mode="single")

    assert "https://example.test/neither" in result.unknown_sources


def test_authorization_is_applied_before_project_filtering():
    """A restricted record must not even be counted as a negative in an authorized view."""
    restricted = "https://example.test/both"
    authorized = set(RECORDS["source_url"]) - {restricted}

    result = select_scope(
        RECORDS, MEMBERSHIPS, studies=["ai26"], mode="single", authorized=authorized
    )

    assert restricted not in urls(result)
    assert restricted in result.excluded_by_access
    assert result.denominators["records_excluded_by_access"] == 1
    assert result.denominators["records_authorized"] == 3
    # The union denominator counts only what the viewer may see.
    assert result.denominators["records_in_scope"] == 1


def test_the_public_demo_never_reaches_a_historical_project():
    with pytest.raises(StudyScopeError, match="historical study 'ep24'"):
        select_scope(RECORDS, MEMBERSHIPS, studies=["ep24"], mode="single")


def test_a_mode_that_does_not_match_the_selection_is_refused():
    with pytest.raises(StudyScopeError, match="exactly one study"):
        select_scope(RECORDS, MEMBERSHIPS, studies=["ai26", "fi27"], mode="single")
    with pytest.raises(StudyScopeError, match="at least two studies"):
        select_scope(RECORDS, MEMBERSHIPS, studies=["ai26"], mode="union")


def test_an_unknown_verdict_is_refused_rather_than_guessed():
    broken = MEMBERSHIPS.copy()
    broken.loc[0, "verdict"] = "probably"

    with pytest.raises(StudyScopeError, match="unknown membership verdict"):
        normalise_memberships(broken)


def test_a_membership_frame_without_a_verdict_column_is_refused():
    with pytest.raises(StudyScopeError, match="missing column"):
        normalise_memberships(pd.DataFrame({"source_url": ["x"], "study_id": ["ai26"]}))


def test_statements_and_edges_are_scoped_to_the_view():
    statements = pd.DataFrame(
        {
            "source_url": ["https://example.test/both", "https://example.test/ai-only"],
            "text": ["in scope", "also in scope"],
        }
    )
    edges = pd.DataFrame(
        {
            "source_url_a": ["https://example.test/both", "https://example.test/both"],
            "source_url_b": ["https://example.test/ai-only", "https://example.test/fi-only"],
        }
    )
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26"], mode="single")
    sources = set(result.records["source_url"])

    assert len(scoped_records(statements, sources)) == 2
    kept = scoped_edges(edges, sources)
    # The edge to an out-of-scope record is dropped: both endpoints must be visible.
    assert len(kept) == 1
    assert kept.iloc[0]["source_url_b"] == "https://example.test/ai-only"


def test_the_selector_offers_only_the_studies_present_in_the_data():
    assert available_scopes(MEMBERSHIPS) == ["ai26", "fi27"]

    with_ep24 = pd.concat(
        [
            MEMBERSHIPS,
            pd.DataFrame({"source_url": ["x"], "study_id": ["ep24"], "verdict": ["yes"]}),
        ],
        ignore_index=True,
    )
    assert available_scopes(with_ep24) == ["ai26", "fi27"]
    assert "ep24" in available_scopes(with_ep24, allow_historical=True)


def test_the_denominators_add_up():
    result = select_scope(RECORDS, MEMBERSHIPS, studies=["ai26", "fi27"], mode="union")
    counts = result.denominators

    assert counts["records_total"] == 4
    assert counts["records_authorized"] == 4
    assert counts["records_in_scope"] == 3
    assert counts["records_unknown_membership"] == 0
    assert counts["records_excluded_by_access"] == 0
    assert counts["records_member_ai26"] == 2
    assert counts["records_member_fi27"] == 2
