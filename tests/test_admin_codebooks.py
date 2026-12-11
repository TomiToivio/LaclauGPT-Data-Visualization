"""Tests for the codebook layers and proposal ledger (issue #346, increment 3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from laclaugpt_visualization.admin_codebooks import (
    CodebookError,
    CodebookLayer,
    EffectiveView,
    LayerDiff,
    Proposal,
    ProposalLedger,
    effective_view,
    fingerprint,
    layer_diff,
    load_codebook_layer,
    validate_layer_id,
)


def write_layer(tmp_path: Path, name: str, *, layer_id: str = "", entries: dict, version: str = "1") -> Path:
    path = tmp_path / f"{name}.yaml"
    payload = {
        "id": layer_id or name,
        "version": version,
        "entries": entries,
    }
    import yaml

    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


class TestLoadLayer:
    def test_load_yaml_layer(self, tmp_path):
        path = write_layer(
            tmp_path,
            "ai26",
            entries={"populism": "a political logic", "hegemony": "a type of articulation"},
        )
        layer = load_codebook_layer(path)
        assert layer.layer_id == "ai26"
        assert layer.entries["populism"] == "a political logic"
        assert layer.fingerprint

    def test_fingerprint_is_stable(self, tmp_path):
        path = write_layer(tmp_path, "ai26", entries={"a": "1"})
        assert fingerprint(load_codebook_layer(path)) == fingerprint(load_codebook_layer(path))

    def test_fingerprint_changes_with_entries(self, tmp_path):
        a = write_layer(tmp_path, "a", entries={"x": "1"})
        b = write_layer(tmp_path, "b", entries={"x": "2"})
        assert fingerprint(load_codebook_layer(a)) != fingerprint(load_codebook_layer(b))

    def test_invalid_layer_id_rejected(self, tmp_path):
        path = write_layer(tmp_path, "bad name", layer_id="UPPER CASE", entries={})
        with pytest.raises(CodebookError):
            load_codebook_layer(path)

    def test_missing_entries_rejected(self, tmp_path):
        path = tmp_path / "x.yaml"
        path.write_text("id: x\nversion: '1'\n", encoding="utf-8")
        with pytest.raises(CodebookError):
            load_codebook_layer(path)

    def test_bad_yaml_rejected(self, tmp_path):
        path = tmp_path / "broken.yaml"
        path.write_text("id: [unclosed\n", encoding="utf-8")
        with pytest.raises(CodebookError):
            load_codebook_layer(path)

    def test_validate_layer_id(self):
        validate_layer_id("ai26.v6")
        with pytest.raises(CodebookError):
            validate_layer_id("Bad ID")


class TestEffectiveView:
    def test_first_layer_wins(self):
        base = CodebookLayer(layer_id="base", path="base.yaml", entries={"a": "1", "b": "2"})
        arena = CodebookLayer(layer_id="arena", path="arena.yaml", entries={"a": "10", "c": "3"})
        view = effective_view([base, arena], layer_order=["base", "arena"])
        assert view.as_mapping() == {"a": "1", "b": "2", "c": "3"}
        by_key = {v.key: v for v in view.values}
        assert by_key["a"].origin_layer == "base"
        assert by_key["c"].origin_layer == "arena"

    def test_conflict_detection(self):
        base = CodebookLayer(layer_id="base", path="base.yaml", entries={"a": "1"})
        other = CodebookLayer(layer_id="other", path="other.yaml", entries={"a": "1"})
        view = effective_view([base, other], layer_order=["base", "other"])
        # no conflict when values are identical
        assert view.conflicts() == ()
        other2 = CodebookLayer(layer_id="other2", path="other2.yaml", entries={"a": "2"})
        view2 = effective_view([base, other2], layer_order=["base", "other2"])
        conflicts = view2.conflicts()
        assert len(conflicts) == 1
        assert conflicts[0].key == "a"
        assert "other2" in conflicts[0].conflicting_layers


class TestLayerDiff:
    def test_added_removed_changed(self):
        before = CodebookLayer(layer_id="l", path="l.yaml", entries={"a": "1", "b": "2", "c": "3"})
        after = CodebookLayer(layer_id="l", path="l.yaml", entries={"a": "1", "b": "20", "d": "4"})
        diff = layer_diff(before, after)
        assert diff.added == ("d",)
        assert diff.removed == ("c",)
        assert diff.changed == (("b", "2", "20"),)
        assert diff.summary() == {"added": 1, "removed": 1, "changed": 1}


class TestProposalLedger:
    def test_propose_and_list(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(
            layer_id="ai26",
            actor="tomi",
            reason="clarify populism",
            diff_dict={"changed": [["populism", "old", "new"]]},
        )
        assert proposal.status == "draft"
        assert proposal.proposal_id.startswith("prop-1-")
        listed = ledger.list()
        assert len(listed) == 1
        assert listed[0].reason == "clarify populism"

    def test_advance_workflow(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(
            layer_id="ai26", actor="tomi", reason="r", diff_dict={}
        )
        reviewed = ledger.advance(proposal.proposal_id, actor="reviewer", new_status="reviewed")
        assert reviewed.status == "reviewed"
        approved = ledger.advance(proposal.proposal_id, actor="approver", new_status="approved")
        assert approved.status == "approved"
        applied = ledger.mark_applied(proposal.proposal_id, actor="operator")
        assert applied.status == "applied"

    def test_reject_after_review(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(layer_id="ai26", actor="tomi", reason="r", diff_dict={})
        rej = ledger.advance(proposal.proposal_id, actor="reviewer", new_status="rejected")
        assert rej.status == "rejected"
        with pytest.raises(CodebookError):
            ledger.advance(proposal.proposal_id, actor="whoever", new_status="approved")

    def test_illegal_advance_rejected(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(layer_id="ai26", actor="tomi", reason="r", diff_dict={})
        with pytest.raises(CodebookError, match="cannot advance"):
            # draft may not jump to applied directly
            ledger.advance(proposal.proposal_id, actor="operator", new_status="applied")

    def test_missing_proposal_rejected(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        with pytest.raises(CodebookError, match="not found"):
            ledger.advance("prop-99-xxxxxx", actor="a", new_status="reviewed")

    def test_advanced_status_is_persisted(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(layer_id="ai26", actor="tomi", reason="r", diff_dict={})
        ledger.advance(proposal.proposal_id, actor="reviewer", new_status="reviewed")
        reloaded = ProposalLedger(tmp_path, now=lambda: "2026-12-11T13:00:00Z")
        assert reloaded.get(proposal.proposal_id).status == "reviewed"

    def test_rejected_is_terminal(self, tmp_path):
        ledger = ProposalLedger(tmp_path, now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(layer_id="ai26", actor="tomi", reason="r", diff_dict={})
        ledger.advance(proposal.proposal_id, actor="reviewer", new_status="rejected")
        with pytest.raises(CodebookError):
            ledger.mark_applied(proposal.proposal_id, actor="operator")