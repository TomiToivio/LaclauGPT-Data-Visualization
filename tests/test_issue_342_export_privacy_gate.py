"""Fail-closed pre-publication gates for the Jeeves handover (#342, #366)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "ai26_demo_export_privacy_gate", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)


def _record(project: str = "ai26") -> dict:
    return {
        "project_id": project,
        "schema_version": "1.0",
        "source_url": "https://example.invalid/fixture",
        "role": "public",
        "public_identity": "public_role_only",
        "source": {"platform": "rss", "arena": "elites"},
        "content": {"text": "synthetic text"},
        "analysis": {"affects": [{"label": "concern", "review_status": "private"}]},
    }


def test_recursive_guard_rejects_review_ids_nested_in_arrays() -> None:
    payload = {
        "project_id": "ai26",
        "analysis": {"affects": [{"label": "fear", "review_status": "secret"}]},
    }
    with pytest.raises(ValueError, match="review_status"):
        bundle.audit_public_payload(payload)


def test_nested_analysis_is_pruned_then_checked(tmp_path: Path) -> None:
    manifest = bundle.write_bundle([_record()], tmp_path)
    row = json.loads((tmp_path / "records.jsonl").read_text(encoding="utf-8").strip())
    assert manifest["records"] == 1
    assert row["analysis"]["affects"][0]["label"] == "concern"
    bundle.audit_public_payload(row)
    assert "review_status" not in json.dumps(row)


def test_non_ai26_corpus_is_rejected_before_public_files_exist(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="non-AI26"):
        bundle.write_bundle([_record(project="ep24")], tmp_path)
    assert not (tmp_path / "records.jsonl").exists()


def test_graph_nested_private_identifiers_block_export(tmp_path: Path) -> None:
    graph = {"project_id": "ai26", "nodes": [{"id": "public-structural-node",
            "analysis": [{"evidence_ids": ["internal-evidence"]}]}]}
    with pytest.raises(ValueError, match=r"evidence_ids"):
        bundle.write_bundle([_record()], tmp_path, graph=graph)
    assert not (tmp_path / "records.jsonl").exists()
    assert not (tmp_path / "graph.json").exists()


def test_graph_structural_ids_are_not_forbidden(tmp_path: Path) -> None:
    """A structural node id is not a private identifier, but #444 still refuses a public graph.

    Two separate facts, pinned together: the identifier rule does not treat ``node-a`` as a
    private evidence handle, and since #444 the exporter refuses any public graph until nodes
    and edges carry role-reviewed provenance ("export records only"). Re-enabling graph export
    is a disclosure decision, not a fixture fix.
    """
    graph = {"project_id": "ai26", "nodes": [{"id": "node-a"}], "edges": []}
    assert bundle.collect_public_violations(graph, graph=True) == []
    with pytest.raises(ValueError, match="role-reviewed node and edge provenance"):
        bundle.write_bundle([_record()], tmp_path, graph=graph)


def test_non_ai26_graph_fails_closed(tmp_path: Path) -> None:
    graph = {"nodes": [{"id": "node-a", "project_id": "ep24"}]}
    with pytest.raises(ValueError, match="non-AI26"):
        bundle.write_bundle([_record()], tmp_path, graph=graph)
