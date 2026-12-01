"""The Researcher Review analysis surface is one named, filtered field set (#410)."""

from __future__ import annotations

import pandas as pd

from laclaugpt_visualization.app import REVIEW_ANALYSIS_FIELDS, _structured_analysis


def test_only_present_analysis_fields_are_returned() -> None:
    row = pd.Series({"entities": ["A"], "topics": [], "not_analysis": "x"})
    values = _structured_analysis(row)
    assert values == {"entities": ["A"], "topics": []}
    assert "not_analysis" not in values


def test_the_review_field_set_names_the_structured_surface_once() -> None:
    assert "formations" in REVIEW_ANALYSIS_FIELDS
    assert "formula_of_populism" in REVIEW_ANALYSIS_FIELDS
    assert len(set(REVIEW_ANALYSIS_FIELDS)) == len(REVIEW_ANALYSIS_FIELDS)
