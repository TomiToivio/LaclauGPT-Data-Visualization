"""Issue #423 — the authorized handoff must survive nullable and additive records.

#423 is a read-only audit of `ai26_database.py`, `canonical.py`, `data.py` and the export
adapters against the shared source-record contract (#438). The audit found two properties
that no existing test pins:

* **nullable metadata** — an optional field that is genuinely absent/unknown must reach the
  handoff as JSON ``null``. Coercing it to ``{}``, ``[]`` or ``""`` invents a value and is a
  silent research-data error, so the export path must be tested with nulls, not only with
  populated records.
* **additive round trip** — a field added *inside* a canonical section by an upstream module
  (`analysis`, `source`, `provenance`) must pass through unchanged, because Visualization is
  downstream and may not know the field yet. Conversely a whole new *top-level* section is
  dropped by the strict whitelist; that is the current contract and it is asserted here so a
  future widening or narrowing is a deliberate decision rather than an accident.

Synthetic records only: no live service, no research data.
"""

from __future__ import annotations

import copy
import json

import pandas as pd

from laclaugpt_visualization.ai26_dashboard import PUBLIC_FIELDS, public_demo_frame
from laclaugpt_visualization.canonical_export import (
    canonical_interop_record,
    canonical_jsonl,
)


def _nullable_record() -> dict:
    """A canonical record whose optional metadata is unknown rather than empty."""
    return {
        "_id": "mongo-only-id",
        "schema_version": "2.0",
        "source_url": "https://example.org/nullable/1",
        "source_native_ids": {},
        "raw_capture": None,
        "source": {
            "platform": "example",
            "author": None,
            "author_fullname": None,
            "created_at": None,
            "language": None,
            "locations": [],
        },
        "content": {"text": None, "title": None},
        "intermediate": {},
        "analysis": {
            "status": "abstained",
            "summary": None,
            "completed_at": None,
            "model_run": None,
        },
        "human_readable": {},
        "review": {},
        "legacy": {},
        "evidence": [],
        "provenance": [
            {
                "id": "prov-1",
                "kind": "collection",
                "created_at": "2026-09-20T12:00:00Z",
                "detail": None,
            }
        ],
    }


def test_nullable_metadata_reaches_the_handoff_as_null_not_as_an_invented_value() -> None:
    exported = canonical_interop_record(_nullable_record())

    assert exported["source"]["author"] is None
    assert exported["source"]["author_fullname"] is None
    assert exported["content"]["text"] is None
    assert exported["analysis"]["summary"] is None
    assert exported["analysis"]["completed_at"] is None
    assert exported["provenance"][0]["detail"] is None
    # Absent optional sections stay absent/empty, never synthesized as populated objects.
    assert exported["intermediate"] == {}
    assert exported["review"] == {}


def test_nullable_metadata_round_trips_through_jsonl_as_json_null() -> None:
    payload = canonical_jsonl([_nullable_record()])

    restored = json.loads(payload.strip())
    assert restored["analysis"]["summary"] is None
    assert restored["source"]["author"] is None
    assert restored["provenance"][0]["detail"] is None
    # Identity is preserved verbatim and no backend key leaks into the serialized handoff.
    assert restored["source_url"] == "https://example.org/nullable/1"
    assert "_id" not in restored


def test_additive_fields_inside_canonical_sections_survive_the_handoff() -> None:
    record = _nullable_record()
    record["analysis"]["provider"] = {"name": "example-model", "version": "1.2.3"}
    record["analysis"]["abstention_reason"] = None
    record["source"]["handoff_ref"] = "handoff-7"
    record["provenance"].append(
        {"id": "prov-2", "kind": "handoff", "created_at": "2026-09-20T12:05:00Z"}
    )
    before = copy.deepcopy(record)

    exported = canonical_interop_record(record)

    assert exported["analysis"]["provider"] == {"name": "example-model", "version": "1.2.3"}
    assert "abstention_reason" in exported["analysis"]
    assert exported["analysis"]["abstention_reason"] is None
    assert exported["source"]["handoff_ref"] == "handoff-7"
    assert [event["id"] for event in exported["provenance"]] == ["prov-1", "prov-2"]
    assert record == before  # the export is detached; the canonical record is not mutated


def test_a_new_top_level_section_is_outside_the_export_whitelist_by_contract() -> None:
    """Current contract: only the enumerated canonical sections cross the handoff boundary.

    This is asserted, not merely tolerated, so that widening the whitelist (or dropping a
    section from it) has to change this test on purpose.
    """
    record = _nullable_record()
    record["future_section"] = {"anything": 1}

    exported = canonical_interop_record(record)

    assert "future_section" not in exported
    assert set(exported) <= set(PUBLIC_FIELDS) | {
        "schema_version",
        "source_url",
        "source_native_ids",
        "raw_capture",
        "source",
        "content",
        "intermediate",
        "analysis",
        "human_readable",
        "review",
        "legacy",
        "source_units",
        "alignments",
        "evidence",
        "provenance",
    }


def test_public_projection_keeps_nullable_metadata_private_by_default() -> None:
    frame = pd.DataFrame(
        [
            {
                "source_url": "https://example.org/public/1",
                "source_text": "public text",
                "analysis_status": "abstained",
                "review_status": None,
                "provenance_events": None,
                "handoff_ref": None,
            }
        ]
    )

    public = public_demo_frame(frame)

    assert set(public.columns) <= set(PUBLIC_FIELDS)
    assert "source_url" in public.columns
    for private in ("review_status", "provenance_events", "handoff_ref"):
        assert private not in public.columns
