import pandas as pd

from laclaugpt_visualization.admin_workspace import entity_matches


def test_exact_lookup_handles_aliases_and_does_not_match_substrings():
    frame = pd.DataFrame([
        {"source_url": "synthetic:1", "entities": [{"name": "Example", "aliases": ["Alias"]}]},
        {"source_url": "synthetic:2", "entities": ["Example extended"]},
        {"source_url": "synthetic:3", "entities": None},
    ])
    assert entity_matches(frame, " EXAMPLE ")["source_url"].tolist() == ["synthetic:1"]
    assert entity_matches(frame, "alias")["source_url"].tolist() == ["synthetic:1"]
    assert entity_matches(frame, "exam").empty
    assert entity_matches(frame, "").empty


def test_missing_columns_and_empty_frame():
    assert entity_matches(pd.DataFrame({"source_url": ["synthetic:1"]}), "x").empty
    assert entity_matches(pd.DataFrame(), "x").empty
