"""The copyable public demo: allowlist, bundle contract and view surface (issue #342)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from laclaugpt_visualization.ai26_dashboard import DEMO_TABS
from laclaugpt_visualization.config import Settings


def _stored() -> dict:
    """One stored AI26 record with exactly the fields a demo must not leak."""
    return {
        "_id": "mongo-only",
        "result": {
            "schema_version": "1.0.0",
            "role": "public",
            "public_identity": "public_role_only",
            "project_id": "ai26",
            "source_url": "https://example.test/post/1",
            "source_native_ids": {"platform_post_id": "1"},
            "source": {
                "platform": "x",
                "author": "synthetic",
                "created_at": "2026-11-01T10:00:00+00:00",
                "arena": "elites",
                "language": "en",
                "raw_metadata": {"engagement": {"like_count": 3}},
            },
            "content": {
                "title": "Synthetic title",
                "text": "Synthetic text about pacing.",
                "media_references": [{"kind": "image", "url": "https://example.test/i.jpg"}],
            },
            "analysis": {
                "summary": "Synthetic summary.",
                "formations": ["ai safety"],
                "plugin_results": {"dna_statement_coding": {"proposal": {"statements": []}}},
                "model_runs": [{"model": "synthetic", "endpoint": "http://private.test"}],
            },
            "raw_capture": {"payload": {"cookies": "not public"}},
            "provenance": [{"collector": "synthetic", "git_commit": "abc"}],
            "review": {"reviewer": "private"},
        },
    }


def test_the_bundle_keeps_only_allowlisted_fields() -> None:
    from scripts.export_ai26_demo_bundle import public_record

    row = public_record(_stored())
    assert row is not None
    text = json.dumps(row, sort_keys=True)
    assert row["source_url"] == "https://example.test/post/1"
    assert row["source"]["arena"] == "elites"
    assert row["content"]["text"] == "Synthetic text about pacing."
    assert row["analysis"]["summary"] == "Synthetic summary."
    for leaked in (
        "cookies",
        "not public",
        "private.test",
        "reviewer",
        "platform_post_id",
        "media_references",
        "raw_capture",
        "provenance",
        "mongo-only",
        "plugin_results",
    ):
        assert leaked not in text, leaked


def test_a_record_without_identity_or_text_is_dropped() -> None:
    from scripts.export_ai26_demo_bundle import public_record

    anonymous = _stored()
    # Issue #366: the stored record carries the identity, the nested envelope carries the content,
    # so "no identity" means neither level names a URL.
    anonymous["result"].pop("source_url", None)
    anonymous.pop("source_url", None)
    assert public_record(anonymous) is None

    empty = _stored()
    empty["result"]["content"] = {"title": "", "text": ""}
    assert public_record(empty) is None


def test_x_and_bluesky_records_survive_the_public_projection() -> None:
    from scripts.export_ai26_demo_bundle import public_record

    for platform in ("x", "bluesky"):
        document = _stored()
        document["result"]["source"]["platform"] = platform
        row = public_record(document)
        assert row is not None
        assert row["source"]["platform"] == platform
        assert row["source"]["arena"] == "elites"
        assert row["content"]["text"] == "Synthetic text about pacing."
        assert row["analysis"]["summary"] == "Synthetic summary."
        serialized = json.dumps(row, sort_keys=True)
        for leaked in (
            "cookies",
            "not public",
            "private.test",
            "reviewer",
            "platform_post_id",
            "media_references",
            "raw_capture",
            "provenance",
            "mongo-only",
            "plugin_results",
        ):
            assert leaked not in serialized, (platform, leaked)


def test_the_public_graph_keeps_endpoints_but_drops_provenance_and_review_state() -> None:
    from scripts.export_ai26_demo_bundle import public_graph

    graph = {
        "project_id": "ai26",
        "schema_version": "1.0.0",
        "snapshot_sha256": "a" * 64,
        "metadata": {"internal": "must not travel"},
        "nodes": [
            {
                "id": "n1",
                "kind": "actor",
                "label": "Synthetic actor",
                "layer": "sna",
                "uri": "https://example.test/n1",
                "provenance": {"evidence_ids": ["evidence:private"]},
                "properties": {"review_status": "reviewed"},
            }
        ],
        "edges": [
            {
                "id": "e1",
                "source": "n1",
                "target": "n2",
                "kind": "mentions",
                "layer": "sna",
                "weight": 1,
                "directed": True,
                "provenance": {
                    "source_url": "https://example.test/post/1",
                    "evidence_ids": ["evidence:private"],
                    "provenance_id": "prov:private",
                },
                "properties": {"review_status": "reviewed", "internal": "must not travel"},
                "snapshot_id": "private-snapshot",
            }
        ],
    }
    public = public_graph(graph)
    serialized = json.dumps(public, sort_keys=True)
    assert public["project_id"] == "ai26"
    assert public["nodes"][0]["label"] == "Synthetic actor"
    assert public["edges"][0]["source_url"] == "https://example.test/post/1"
    assert "provenance" not in public["edges"][0]
    for leaked in (
        "evidence:private",
        "prov:private",
        "reviewed",
        "private-snapshot",
        "must not travel",
    ):
        assert leaked not in serialized, leaked


def test_a_capped_mongo_export_is_refused(tmp_path: Path) -> None:
    from scripts.export_ai26_demo_bundle import main

    with pytest.raises(SystemExit) as stopped:
        main(
            [
                "--from-mongo",
                "--approve-scope",
                "--limit",
                "50",
                "--output",
                str(tmp_path / "bundle"),
            ]
        )
    assert stopped.value.code == 2


def test_writing_a_bundle_records_a_checksum_and_an_as_of_stamp(tmp_path: Path) -> None:
    from scripts.export_ai26_demo_bundle import _sha256, write_bundle

    manifest = write_bundle([_stored()], tmp_path, as_of="2026-11-26T00:00:00+00:00")
    assert manifest["records"] == 1
    assert manifest["data_as_of"] == "2026-11-26T00:00:00+00:00"
    assert manifest["files"]["records.jsonl"] == _sha256(tmp_path / "records.jsonl")
    assert (tmp_path / "README.md").read_text().count("LACLAUGPT_VIS_DEMO_MODE") == 1
    assert json.loads((tmp_path / "manifest.json").read_text())["bundle_version"] == 1


def test_an_empty_public_bundle_is_refused(tmp_path: Path) -> None:
    from scripts.export_ai26_demo_bundle import write_bundle

    with pytest.raises(ValueError, match="allowlist"):
        write_bundle([], tmp_path)


def test_a_full_corpus_bundle_can_keep_an_identifiable_record_without_text(
    tmp_path: Path,
) -> None:
    from scripts.export_ai26_demo_bundle import public_record, write_bundle

    empty = _stored()
    empty["result"]["content"] = {"title": "", "text": ""}
    assert public_record(empty) is None
    assert public_record(empty, require_text=False)["source_url"] == "https://example.test/post/1"

    manifest = write_bundle([_stored(), empty], tmp_path, include_empty=True)
    assert manifest["records"] == 2
    assert manifest["dropped_records"] == 0


def test_the_demo_renders_only_read_only_views() -> None:
    assert DEMO_TABS == ("Explore", "Networks", "Records")
    for private_view in ("Reports", "RAG Chat", "Configuration", "Hermes", "Diagnostics"):
        assert private_view not in DEMO_TABS


def test_demo_mode_is_off_unless_asked_for() -> None:
    assert Settings(_env_file=None).demo_mode is False
    demo = Settings(_env_file=None, demo_mode=True, demo_bundle=Path("/tmp/bundle/records.jsonl"))
    assert demo.demo_mode is True
    assert demo.demo_bundle == Path("/tmp/bundle/records.jsonl")


def test_the_live_dataset_source_is_opt_in_and_explicit() -> None:
    """A copy reads a bundle unless the operator names the live source (issue #342)."""
    default = Settings(_env_file=None)
    assert default.demo_source == "bundle"
    live = Settings(_env_file=None, demo_mode=True, demo_source="live")
    assert live.demo_source == "live"
    # Demo mode is still off by default, so the research deployment is untouched.
    assert default.demo_mode is False


def test_the_demo_refuses_a_non_ai26_project() -> None:
    """EP24 is an official university project and is never served by this demo (issue #342)."""
    import inspect

    from laclaugpt_visualization import ai26_dashboard

    source = inspect.getsource(ai26_dashboard.run_demo)
    assert "EP24 is out of scope" in source
    assert source.index("EP24 is out of scope") < source.index("_demo_frame")
    assert ai26_dashboard.AI26_PROJECT_ID == "ai26"
