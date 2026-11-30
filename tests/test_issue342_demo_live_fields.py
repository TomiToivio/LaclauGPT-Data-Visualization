"""The :8504 dashboard must be safe to show a visitor (#342 owner decision).

The decision is explicit: keep the full real-time AI26 dataset, but serve only Explore, Networks
and Records, with no upload, no raw export, no review state, no provenance internals and no
internal identifiers. The narrowing is a projection applied before any view sees the frame, so a
view added later cannot widen it by accident.
"""

from __future__ import annotations

import pandas as pd
import pytest

from laclaugpt_visualization.ai26_dashboard import (
    DEMO_TABS,
    PUBLIC_FIELDS,
    public_demo_frame,
)
from laclaugpt_visualization.config import Settings


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "source_url": "https://example.org/post",
                "content_title": "A public title",
                "source_author": "public-account",
                "source_platform": "rss",
                "source_timestamp": "2026-11-27",
                "arena": "elites",
                "source_text": "Public source text.",
                "summary": "Analysis summary.",
                "formations": ["techno-optimism"],
                "analysis_status": "analyzed",
                # everything below must not reach a visitor
                "review_status": "reviewed",
                "provenance": [{"run_id": "secret-run", "evidence_ids": ["ev-42"]}],
                "raw_capture": {"ref": "s3://private/raw.json", "payload": {"cookie": "x"}},
                "record_id": "6f1c-internal",
                "mongodb_id": "665f-internal",
                "diagnostics": {"host": "laskin01"},
            }
        ]
    )


def test_public_projection_keeps_the_research_surface_and_drops_private_fields() -> None:
    projected = public_demo_frame(_frame())
    assert "source_url" in projected and "summary" in projected and "arena" in projected
    for private in ("review_status", "provenance", "raw_capture", "record_id", "mongodb_id",
                    "diagnostics"):
        assert private not in projected.columns


def test_projection_is_the_allowlist_not_a_blacklist() -> None:
    """A column added later stays private until someone puts it on PUBLIC_FIELDS."""
    extra = public_demo_frame(_frame().assign(brand_new_private_field="leak"))
    assert "brand_new_private_field" not in extra.columns
    assert set(extra.columns) <= set(PUBLIC_FIELDS)


def test_demo_source_defaults_to_bundle_and_live_is_explicit(monkeypatch) -> None:
    assert Settings(project_id="ai26").demo_source == "bundle"
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_SOURCE", "live")
    assert Settings(project_id="ai26").demo_source == "live"


def test_both_demo_sources_exist_and_bundle_is_the_default() -> None:
    """The owner decision needs live; a copy without a store keeps working from a bundle."""
    assert Settings(project_id="ai26").demo_source in {"bundle", "live"}
    assert Settings(project_id="ai26").demo_source == "bundle"


def test_the_visitor_surface_is_three_read_only_views() -> None:
    assert DEMO_TABS == ("Explore", "Networks", "Records")


@pytest.mark.parametrize("forbidden", ["Reports", "RAG Chat", "Configuration", "Hermes",
                                       "Diagnostics", "Monitor"])
def test_operator_surfaces_are_not_part_of_the_demo(forbidden: str) -> None:
    assert forbidden not in DEMO_TABS
