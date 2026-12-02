"""The flattened record is a contract: one row the dashboards read (#410).

`flatten_canonical` is the single place where a nested canonical record becomes the flat row that
every page, chart and export reads. That makes its **key set** a stable interface — adding one is a
decision, removing one breaks a page silently. This test pins the whole output against a recorded
golden file, so a refactor that changes behaviour fails here instead of on a researcher's screen.
"""

from __future__ import annotations

import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from laclaugpt_visualization.canonical import flatten_canonical

GOLDEN = pathlib.Path(__file__).resolve().parent / "fixtures" / "flatten_golden.json"


def sample_record() -> dict:
    """One record that touches every branch: text, transcript, frames, media, analysis, legacy."""
    return {
        "schema_version": "1.2.0",
        "source_url": "https://example.org/item/1",
        "source": {
            "platform": "web",
            "author": "Aino Esimerkki",
            "language": "fi",
            "created_at": "2026-01-01T00:00:00+00:00",
            "collected_at": "2026-01-02T00:00:00+00:00",
            "raw_metadata": {"arena": "elites"},
        },
        "content": {
            "text": "Tekoälyä koskeva laki.",
            "title": "Otsikko",
            "language": "fi",
            "transcripts": [
                {"language": "fi", "text": "Puhe.", "translated_text": "Speech."},
            ],
            "frames": [{"description": "A lectern."}],
            "media_references": [{"object_ref": "s3://bucket/1.jpg"}],
            "ocr": [{"text": "Kyltti"}],
        },
        "analysis": {
            "status": "done",
            "summary": "Yhteenveto.",
            "completed_at": "2026-01-03T00:00:00+00:00",
            "entities": [{"label": "hallitus"}],
            "topics": ["tekoäly"],
            "nodal_points": ["tekoäly"],
            "us": ["kansa"],
            "them": ["eliitti"],
            "formula_of_populism": {"us": ["kansa"], "frontier": ["eliitti"]},
            "relations": [{"from": "a", "to": "b"}],
        },
        "human_readable": {"summary": "Lyhyt.", "markdown": "# Otsikko"},
        "review": {"status": "approved", "reviewer": "tomi"},
        "legacy": {"positive": 3, "negative": 1},
    }


def test_the_flattened_row_matches_the_recorded_golden():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    produced = json.loads(json.dumps(flatten_canonical(sample_record()), default=str))

    assert produced == golden, (
        "flatten_canonical changed. If the change is intended, regenerate "
        "tests/fixtures/flatten_golden.json and say so in the commit."
    )


def test_the_row_keeps_the_fields_a_researcher_reads():
    row = flatten_canonical(sample_record())

    assert row["document_id"] == "https://example.org/item/1"
    assert row["source_text"] == "Tekoälyä koskeva laki."
    assert row["transcript"] == "Puhe."
    assert row["translated_text"] == "Speech."
    assert row["source_author"] == "Aino Esimerkki"
    assert row["analysis_status"] == "done"
    assert row["summary"] == "Yhteenveto."


def test_legacy_aliases_survive_the_flattening():
    row = flatten_canonical(sample_record())

    assert row["legacy"]["positive"] == 3
    assert row["review_status"] == "approved"
