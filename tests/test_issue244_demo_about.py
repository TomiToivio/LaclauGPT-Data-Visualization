"""The public demo says what it is, what it covers and where the method lives (#244).

A visitor can arrive at the demo from the methods site, a README or a pasted link, and the page has to be
intelligible without that context. Two rules make the block honest: the dataset scope comes from the
bundle's own manifest, never from the project plan, and the boundary — AI26 only, no EP24, no row-level
data — is stated rather than implied.
"""

from __future__ import annotations

from pathlib import Path

from laclaugpt_visualization.demo_about import (
    METHODS_SITE,
    PROJECT_LINKS,
    PUBLICATION_POLICY,
    SOURCE_REPOSITORY,
    about_markdown,
    scope_line,
)
from laclaugpt_visualization.demo_provenance import BundleProvenance

AS_OF = "2026-12-01T23:52:11.158000+00:00"


def manifest(**overrides) -> BundleProvenance:
    values: dict[str, object] = {
        "bundle": Path("/srv/demo/ai26-20261202/records.jsonl"),
        "manifest_present": True,
        "records": 23100,
        "data_as_of": AS_OF,
        "generated_at": "2026-12-02T00:27:49.728316+00:00",
        "platforms": ("arxiv", "bluesky", "youtube"),
        "platforms_requested": ("arxiv", "bluesky", "youtube"),
        "is_full_corpus": True,
    }
    values.update(overrides)
    return BundleProvenance(**values)  # type: ignore[arg-type]


def test_about_block_names_the_project_and_the_method():
    text = about_markdown(manifest())
    assert "AC/DT" in text
    assert "Anarcho-Computational/Discourse-Theoretical" in text
    assert "HEPP" in text
    assert "provisional" in text


def test_about_block_links_the_methods_site_and_the_source_repository():
    text = about_markdown(manifest())
    assert f"]({METHODS_SITE})" in text
    assert f"]({SOURCE_REPOSITORY})" in text
    assert f"]({METHODS_SITE})" in PROJECT_LINKS
    assert f"]({SOURCE_REPOSITORY})" in PROJECT_LINKS
    assert f"]({PUBLICATION_POLICY})" in text


def test_about_block_states_the_boundary():
    text = about_markdown(manifest())
    assert "AI26 only" in text
    assert "EP24" in text
    assert "row-level research data" in text
    assert "not a dataset release" in text


def test_scope_comes_from_the_manifest():
    line = scope_line(manifest())
    assert "23 100 records" in line
    assert "arxiv, bluesky, youtube" in line


def test_scope_reports_requested_platforms_when_none_were_observed():
    line = scope_line(manifest(platforms=(), platforms_requested=("arxiv", "web")))
    assert "platforms requested arxiv, web" in line


def test_a_bundle_without_a_manifest_is_reported_as_unverified():
    line = scope_line(manifest(manifest_present=False, records=None, platforms=()))
    assert "does not record its own scope" in line
    assert "unverified" in line


def test_a_test_artifact_is_not_presented_as_the_publication_scope():
    line = scope_line(manifest(is_full_corpus=False))
    assert "test artifact" in line
    assert "not the publication scope" in line


def test_navigation_and_evidence_guide():
    for module in ("Collection", "Analysis", "Visualization"):
        assert f"]({SOURCE_REPOSITORY}-Data-{module}#readme)" in PROJECT_LINKS
    assert f"]({METHODS_SITE}research/)" in PROJECT_LINKS
    text = about_markdown(manifest(is_full_corpus=False))
    assert "Published study" in text and "https://hrcak.srce.hr/352155" in text
    assert "Draft" in text and "LaclauGPT_Ideological_Contestation_Over_AI.md" in text
    assert "HEPP-2026-12-21-LaclauGPT.pptx" in text
    assert "read-only" in text and "invented headline" in text
