"""The public value gate must refuse identifiers, not the letters `ev:` inside prose.

Found by auditing the live corpus: the export refused 38 values because the literal substring `ev:`
appeared in them — including the paper title "Tev: Scaling Long-Horizon Agentic Environments" and
JavaScript captured as page text. A gate that cannot tell an evidence handle from a word in a title
does not protect the corpus; it just makes publication impossible.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _exporter():
    path = ROOT / "scripts" / "export_ai26_demo_bundle.py"
    spec = importlib.util.spec_from_file_location("demo_exporter_signature", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["demo_exporter_signature"] = module
    spec.loader.exec_module(module)
    return module


exporter = _exporter()


def test_an_evidence_handle_is_still_refused() -> None:
    assert exporter.PRIVATE_ID_SIGNATURE.search("quoted from ev:9f2c1ab4 in the codebook")
    assert exporter.PRIVATE_ID_SIGNATURE.search("see prov:0a1b2c3d for the chain")


def test_a_word_that_ends_in_ev_does_not_match() -> None:
    assert (
        exporter.PRIVATE_ID_SIGNATURE.search("tev: scaling long-horizon agentic environments")
        is None
    )
    assert exporter.PRIVATE_ID_SIGNATURE.search("(window.NREUM||(NREUM={})).init={ajax:{") is None


def test_an_identifier_needs_its_hexadecimal_id() -> None:
    assert exporter.PRIVATE_ID_SIGNATURE.search("ev:") is None
    assert exporter.PRIVATE_ID_SIGNATURE.search("prov:xyz") is None


def test_write_bundle_publishes_a_row_whose_text_mentions_tev() -> None:
    document = {
        "source_url": "https://example.invalid/paper",
        "project_id": "ai26",
        "result": {
            "role": "public",
            "public_identity": "public_role_only",
            "arena": "elites",
            "content": {"title": "Tev: Scaling Long-Horizon Agentic Environments", "text": "body"},
            "analysis": {"summary": "s"},
        },
    }
    row = exporter.public_record(document)
    assert row is not None
    exporter.audit_public_payload(row)


def test_a_row_carrying_an_evidence_handle_is_refused_at_write_time() -> None:
    document = {
        "source_url": "https://example.invalid/paper",
        "project_id": "ai26",
        "result": {
            "role": "public",
            "public_identity": "public_role_only",
            "arena": "elites",
            "content": {"title": "t", "text": "quoted from ev:9f2c1ab4"},
            "analysis": {"summary": "s"},
        },
    }
    row = exporter.public_record(document)
    assert row is not None
    with pytest.raises(ValueError, match="evidence or provenance identifier"):
        exporter.audit_public_payload(row)
