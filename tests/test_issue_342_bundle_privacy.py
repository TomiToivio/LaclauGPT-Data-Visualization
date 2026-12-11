"""A public bundle must not carry the private machinery of a reading (#342).

The export's docstring promises that review state and provenance internals never leave the private
side, and its allowlists enforce that at the **top level** of `source`, `content` and `analysis`. They
did not look inside the nested objects those sections contain, so every `analysis.affects[]` and
`analysis.antagonisms[]` entry still shipped `review_status`, `provenance_id`, `evidence_ids` and
`object_id` — a researcher's working state and links back to private evidence, inside a bundle whose
entire purpose is that they stay private.

Measured before the fix, on 400 records of a real export: `review_status` and `provenance_id` on every
nested object, `evidence_ids` on most. These tests pin the fix at the level that was missing.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "export_ai26_demo_bundle", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)


def _record(analysis: dict) -> dict:
    return {
        "_id": "mongo-internal-id",
        "project_id": "ai26",
        "role": "public",
        "public_identity": "public_role_only",
        "source_url": "https://example.org/a",
        "source": {"platform": "web", "author": "someone", "created_at": "2026-11-01T00:00:00Z",
                   "arena": "elites", "raw_metadata": {"secret": "x"}},
        "content": {"text": "text the demo may show", "raw_capture": {"blob": "no"}},
        "provenance": [{"endpoint": "private"}],
        "review": {"status": "ACCEPTED"},
        "analysis": analysis,
    }


def _public(analysis: dict) -> dict:
    out = bundle.public_record(_record(analysis), require_text=False)
    assert out is not None
    return out


class TestNestedObjectsAreReduced:
    def test_a_nested_object_loses_review_state_and_evidence_links(self) -> None:
        out = _public(
            {"affects": [{
                "object_id": "affect:1", "label": "fear", "kind": "affect",
                "description": "anxiety about automation", "confidence": 0.6,
                "uncertainty": "single span", "provenance_id": "prov:9",
                "review_status": "PROVISIONAL", "evidence_ids": ["ev:1"],
                "metadata": {"internal": "x"},
            }]}
        )
        affect = out["analysis"]["affects"][0]
        assert affect["label"] == "fear"
        assert affect["description"] == "anxiety about automation"
        assert affect["confidence"] == 0.6
        for private in ("object_id", "provenance_id", "review_status", "evidence_ids", "metadata"):
            assert private not in affect, private

    def test_relations_are_reduced_too(self) -> None:
        out = _public(
            {"antagonisms": [{
                "relation_id": "rel:1", "relation_type": "antagonism",
                "source_ref": "us", "target_ref": "them",
                "provenance_id": "prov:1", "review_status": "ACCEPTED",
                "evidence_ids": ["ev:2"],
            }]}
        )
        rel = out["analysis"]["antagonisms"][0]
        assert rel.get("relation_type") == "antagonism"
        for private in ("relation_id", "provenance_id", "review_status", "evidence_ids",
                        "source_ref", "target_ref"):
            assert private not in rel, private

    def test_the_top_level_sections_still_survive(self) -> None:
        out = _public({"summary": "a summary", "topics": [{"label": "regulation", "kind": "topic"}]})
        assert out["analysis"]["summary"] == "a summary"
        assert out["analysis"]["topics"][0]["label"] == "regulation"

    def test_an_allowlisted_section_that_is_not_a_discourse_object_is_untouched(self) -> None:
        """``uncertainty`` is a string, not an object; pruning must not eat it."""
        out = _public({"uncertainty": "insufficient evidence", "status": "coded"})
        assert out["analysis"]["uncertainty"] == "insufficient evidence"
        assert out["analysis"]["status"] == "coded"


class TestTopLevelAllowlistStillHolds:
    def test_mongo_ids_provenance_review_and_raw_capture_never_appear(self) -> None:
        out = _public({"summary": "s"})
        blob = json.dumps(out)
        assert "_id" not in out
        for token in ("mongo-internal-id", "raw_capture", "raw_metadata", "endpoint"):
            assert token not in blob, token
        assert "provenance" not in out and "review" not in out

    def test_identity_and_timing_survive_so_a_record_can_be_traced(self) -> None:
        out = _public({"summary": "s"})
        assert out["source_url"] == "https://example.org/a"
        assert out["source"]["created_at"] == "2026-11-01T00:00:00Z"
        assert out["content"]["text"] == "text the demo may show"
