from datetime import date

import pytest

from laclaugpt_visualization.research_scope import explicit_scope, normalize_scope


def test_intersection_and_inclusive_end():
    scope = explicit_scope(
        {"actors": ["A", "B"], "publication_start": "2026-01-02T00:00:00Z"},
        actors="B,C", start=date(2026, 1, 1), end=date(2026, 1, 3),
    )
    assert scope == {
        "actors": ["B"], "publication_start": "2026-01-02T00:00:00+00:00",
        "publication_end_exclusive": "2026-01-04T00:00:00+00:00",
    }


@pytest.mark.parametrize("filters", [
    {"project_id": "ep24"},
    {"actors": "A"},
    {"publication_start": "2026-01-01"},
    {"actors": [""]},
])
def test_invalid_filters_fail_closed(filters):
    with pytest.raises(ValueError):
        normalize_scope(filters)


def test_disjoint_scope_and_reversed_dates():
    with pytest.raises(ValueError):
        explicit_scope({"actors": ["A"]}, actors="B")
    with pytest.raises(ValueError):
        explicit_scope({}, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_empty_research_scope():
    assert explicit_scope({"actors": [], "publication_start": None}) == {}
