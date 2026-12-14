"""The shared source-record contract survives the visualization adapters (#423).

The issue asks for four things that are easy to claim and easy to lose:

1. **Additive round trip.** A field this repository has never heard of must survive
   `reconstruct_canonical`, because Collection and Analysis add fields on their own schedule and a
   viewer that drops the unknown ones silently truncates the record.
2. **Nullable metadata.** A stored `null` is information ("no value was recorded"), not an absence
   to be filled with `{}` or `""`.
3. **The nested API contract.** Flattening to dashboard columns must not destroy the nested record
   the API still serves.
4. **No private material in the public export.** Evidence ids, provenance ids, review state, raw
   capture and researcher bookkeeping never reach a public bundle.

Every assertion is about behaviour that already exists; these tests pin it so a refactor cannot
quietly remove it.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "ai26_demo_export_contract", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)

from laclaugpt_visualization.canonical import (  # noqa: E402
    flatten_canonical,
    reconstruct_canonical,
    unwrap_envelope,
)


def _document() -> dict:
    """One AI26 record with every private field the export must drop."""
    return {
        "project_id": "ai26",
        "schema_version": "1.0",
        "source_url": "https://example.invalid/posts/1",
        "source": {
            "platform": "x",
            "arena": "grassroots",
            "author": "A Named Person",
            "relevance": "relevant",
            "metadata": None,
            # A field added upstream after this adapter was written.
            "future_flag": True,
        },
        "content": {"text": "A post about a datacentre and a household bill.", "title": None},
        "raw_capture": {"payload": {"body": "raw"}, "metadata": {"preservation": "live"}},
        "provenance": [{"provenance_id": "prov:abc1234", "worker": "w-1"}],
        "analysis": {
            "summary": "A grievance about electricity prices.",
            "signifiers": [
                {
                    "object_id": "signifiers:1",
                    "label": "datacentre",
                    "evidence_ids": ["ev:deadbeef"],
                    "provenance_id": "prov:abc1234",
                    "review_status": "PROVISIONAL",
                    "confidence": 0.7,
                }
            ],
            "formula_of_populism": {"populist": False, "non_populist_reason": "no chain"},
        },
        "future_field": {"keep": "me"},
    }


# ---------------------------------------------------------------------------------------------
# 1. Additive round trip
# ---------------------------------------------------------------------------------------------


def test_unknown_top_level_field_survives_reconstruction():
    reconstructed = reconstruct_canonical(_document())
    assert reconstructed["future_field"] == {"keep": "me"}


def test_unknown_nested_field_survives_reconstruction():
    reconstructed = reconstruct_canonical(_document())
    assert reconstructed["source"]["future_flag"] is True


def test_reconstruction_does_not_mutate_the_input():
    document = _document()
    reconstruct_canonical(document)
    assert "future_field" in document
    assert "intermediate" not in document, "reconstruction must copy, not extend the caller's record"


# ---------------------------------------------------------------------------------------------
# 2. Nullable metadata
# ---------------------------------------------------------------------------------------------


def test_a_stored_null_is_preserved_rather_than_filled_in():
    reconstructed = reconstruct_canonical(_document())
    assert reconstructed["source"]["metadata"] is None
    assert reconstructed["content"]["title"] is None


def test_json_encoded_sections_are_decoded_and_missing_ones_default():
    document = _document()
    document["analysis"] = json.dumps(document["analysis"])
    document.pop("intermediate", None)
    reconstructed = reconstruct_canonical(document)
    assert reconstructed["analysis"]["summary"] == "A grievance about electricity prices."
    assert reconstructed["intermediate"]["stage_outputs"] == {}


# ---------------------------------------------------------------------------------------------
# 3. The nested API contract
# ---------------------------------------------------------------------------------------------


def test_envelope_identity_is_kept_and_transport_provenance_is_separate():
    document = _document()
    envelope = {
        "run_id": "run-7",
        "source_url": "https://example.invalid/posts/1",
        "provenance": {"worker": "w-1", "host": "noopunk"},
        "result": document,
    }
    unwrapped = unwrap_envelope(envelope)
    assert unwrapped["run_id"] == "run-7"
    assert unwrapped["transport_provenance"] == {"worker": "w-1", "host": "noopunk"}
    assert isinstance(unwrapped["provenance"], list), "the canonical provenance list must win"


def test_flattening_keeps_the_nested_record_intact():
    document = _document()
    flattened = flatten_canonical(document)
    # The dashboard row is a projection: the caller's record is untouched.
    assert isinstance(flattened, dict) and flattened
    assert document["analysis"]["signifiers"][0]["object_id"] == "signifiers:1"
    assert "source_url" in flattened


# ---------------------------------------------------------------------------------------------
# 4. No private material in the public export
# ---------------------------------------------------------------------------------------------

PRIVATE_KEYS = (
    "raw_capture",
    "provenance",
    "provenance_id",
    "evidence_ids",
    "evidence_id",
    "review_status",
    "object_id",
    "relation_id",
    "metadata",
    "future_field",
)


def test_public_record_drops_every_private_key():
    public = bundle.public_record(_document())
    assert public is not None
    for key in PRIVATE_KEYS:
        assert key not in public
        assert key not in public["source"]
        assert key not in public["content"]
        assert key not in public["analysis"]


def test_public_record_drops_private_keys_inside_nested_analysis_objects():
    public = bundle.public_record(_document())
    signifier, = public["analysis"]["signifiers"]
    assert signifier["label"] == "datacentre"
    assert signifier["confidence"] == 0.7
    for key in ("object_id", "evidence_ids", "provenance_id", "review_status"):
        assert key not in signifier


def test_public_record_carries_no_evidence_or_provenance_handle():
    public = bundle.public_record(_document())
    serialized = json.dumps(public)
    assert bundle.PRIVATE_ID_SIGNATURE.search(serialized.lower()) is None


def test_a_grassroots_author_is_pseudonymised_and_a_public_role_author_is_not():
    grassroots = bundle.public_record(_document())
    assert grassroots["source"]["author"].startswith("anon:")

    document = _document()
    document["source"]["arena"] = "parliamentary"
    document["source"]["author"] = "A Member Of Parliament"
    public = bundle.public_record(document)
    assert public["source"]["author"] == "A Member Of Parliament"
