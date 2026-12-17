"""Regression tests for the EP24 8502 free-text search."""
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from laclaugpt_visualization.ep24_presentation import search_records

ROOT = Path(__file__).resolve().parents[1]


def test_search_records_is_case_insensitive_substring_over_researcher_fields():
    frame = pd.DataFrame([
        {"country": "fi", "video_id": "v1", "title": "Orbán and the migration crisis",
         "asr_transcript": "Straight talk about borders", "prompt": "SECRETWORD",
         "_storage_id": "HIDDEN"},
        {"country": "pl", "video_id": "v2", "title": "Economic sovereignty",
         "asr_transcript": "Talking about taxes"},
    ])
    mask, fields = search_records(frame, "MIGRATION")
    assert mask.tolist() == [True, False]
    assert fields == ["Title"]

    mask, fields = search_records(frame, "borders")
    assert mask.tolist() == [True, False]
    assert fields == ["Original transcript"]

    # Technical/hidden columns are not part of the researcher frame and must never match.
    mask, fields = search_records(frame, "secretword")
    assert not mask.any() and fields == []
    mask, fields = search_records(frame, "hidden")
    assert not mask.any() and fields == []

    mask, fields = search_records(frame, "")
    assert mask.all() and fields == []


def test_app_sidebar_search_filters_the_corpus(tmp_path, monkeypatch):
    pd.DataFrame([
        {"country": "finland", "video_id": "v1", "title": "Migration and borders",
         "source_type": "tiktok"},
        {"country": "poland", "video_id": "v2", "title": "Tax policy explainer",
         "source_type": "youtube"},
    ]).to_csv(tmp_path / "combined.csv", index=False)
    monkeypatch.setenv("LACLAUGPT_VIS_ANALYSIS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LACLAUGPT_VIS_DEMO_PASSWORD", raising=False)
    app = AppTest.from_file(str(ROOT / "src/laclaugpt_visualization/ep24_reprocessed_app.py"))
    app.run(timeout=30)
    assert not app.exception

    search = next(x for x in app.sidebar.text_input if x.label == "Search all record text")
    search.set_value("migration").run(timeout=60)
    assert not app.exception
    captions = [str(caption.value) for caption in app.sidebar.caption]
    assert any("1 of 2 filtered records contain" in caption for caption in captions), captions
    assert any("Matched fields: Title" in caption for caption in captions), captions
    assert any("1 records match current filters" in str(caption.value) for caption in app.caption)

    # A query with no match leaves the app rendering an empty but valid frame.
    search = next(x for x in app.sidebar.text_input if x.label == "Search all record text")
    search.set_value("no-such-token-xyz").run(timeout=60)
    assert not app.exception
    captions = [str(caption.value) for caption in app.sidebar.caption]
    assert any("0 of 2 filtered records contain" in caption and "No field matched." in caption
               for caption in captions), captions
