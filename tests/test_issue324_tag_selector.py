"""One tag at a time in the AI26 dashboard (#324).

The owner's rule is that a view shows a single tag. The rule lives in `tag_query` so it is testable without
a database, and so the record read and the counts beside it cannot drift apart.
"""

from __future__ import annotations

import pytest

from laclaugpt_visualization.ai26_database import VALID_TAGS, tag_query


def test_no_tag_is_the_untagged_project_view():
    assert tag_query(None) == {}


def test_each_canonical_tag_narrows_the_query():
    for tag in VALID_TAGS:
        assert tag_query(tag) == {"tags": tag}


def test_an_unknown_tag_is_refused_rather_than_ignored():
    """A typo that quietly renders the whole corpus is the failure this guard exists for."""
    with pytest.raises(ValueError, match="unknown tag"):
        tag_query("EP24")  # the retired name: EU is canonical since the 2026-12-14 directive


def test_the_tag_is_a_single_value_not_a_list():
    """One tag per view: a list would pool denominators the reader cannot reconstruct."""
    assert tag_query("FI") == {"tags": "FI"}
