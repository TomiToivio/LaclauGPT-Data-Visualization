"""Issue #346 MVP acceptance flow — end-to-end, synthetic data, no LLM.

The issue's delivery sequence ends with: demonstrate, on synthetic/approved
sample data, editing a wiki entity, adding an alias/translation, inspecting
an effective codebook, finding a data record, and rolling back — with no LLM
required for ordinary editing/exact lookup. This test is that demonstration,
spanning the four admin domain modules without a live Streamlit session.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from laclaugpt_visualization.admin_codebooks import (
    ProposalLedger,
    effective_view,
    load_codebook_layer,
)
from laclaugpt_visualization.admin_datasets import (
    export_columns,
    page_slice,
    profile_dataframe,
)
from laclaugpt_visualization.admin_resolution import ResolutionStore
from laclaugpt_visualization.admin_wiki import Entity, EntityWiki

import yaml


def seed_wiki(root: Path) -> EntityWiki:
    store = EntityWiki(root, now=lambda: "2026-12-11T12:00:00Z")
    store.create(
        Entity(
            entity_id="populism",
            canonical_name="Populism",
            entity_type="concept",
            aliases=("populismi",),
            labels={"fi": "populismi"},
            description="A political logic, not an ideology.",
            scopes=("ai26", "en"),
            sources=("sources/On_Populist_Reason.pdf",),
        ),
        actor="tomi",
        reason="seed",
    )
    return store


def seed_resolution(root: Path) -> ResolutionStore:
    store = ResolutionStore(root, now=lambda: "2026-12-11T12:00:00Z")
    store.create(
        entity_id="populism",
        term="people-centrism",
        equivalence="synonym",
        actor="tomi",
        reason="seed",
    )
    return store


def seed_codebooks(root: Path) -> list:
    root.mkdir(parents=True, exist_ok=True)
    (root / "base.yaml").write_text(
        yaml.safe_dump(
            {
                "id": "base",
                "version": "1",
                "entries": {"populism": "a political logic", "hegemony": "articulation"},
            }
        ),
        encoding="utf-8",
    )
    (root / "ai26.yaml").write_text(
        yaml.safe_dump(
            {
                "id": "ai26",
                "version": "2",
                "entries": {"populism": "a political logic in the Laclauian sense"},
            }
        ),
        encoding="utf-8",
    )
    return [load_codebook_layer(root / "base.yaml"), load_codebook_layer(root / "ai26.yaml")]


def sample_frame(n: int = 40) -> pd.DataFrame:
    rows = []
    for i in range(n):
        rows.append(
            {
                "source_url": f"https://pub.example/{i}",
                "country": "FI",
                "signifiers": "populism" if i % 2 == 0 else None,
                "analysis_status": "done" if i % 3 else "pending",
            }
        )
    return pd.DataFrame(rows)


class TestMVPLifecycle:
    def test_wiki_edit_alias_lookup_and_rollback(self, tmp_path):
        store = seed_wiki(tmp_path / "wiki")
        # ordinary editing must work with no embeddings/LLM: exact lookup by alias
        assert store.exact_lookup("populismi").entity_id == "populism"
        updated = store.update(
            "populism",
            actor="researcher",
            reason="clarify",
            changes={"description": "A political logic, not an ideology proper."},
        )
        assert updated.revision == 2
        # rollback restores the first revision as a new revision
        restored = store.rollback("populism", 1, actor="tomi", reason="undo")
        assert restored.description == "A political logic, not an ideology."
        assert restored.revision == 3

    def test_alias_and_translation_join(self, tmp_path):
        wiki = seed_wiki(tmp_path / "wiki")
        resolution = seed_resolution(tmp_path / "resolution")
        # resolution candidates map the alias back to the same stable id
        hits = resolution.candidates("people-centrism")
        assert hits
        assert hits[0].entity_id == wiki.exact_lookup("populism").entity_id

    def test_effective_codebook_origin_and_conflict(self, tmp_path):
        layers = seed_codebooks(tmp_path / "codebooks")
        view = effective_view(layers, layer_order=["base", "ai26"])
        mapping = view.as_mapping()
        assert mapping["populism"].startswith("a political logic")
        # first layer wins
        by_key = {v.key: v for v in view.values}
        assert by_key["populism"].origin_layer == "base"
        assert view.conflicts()  # base and ai26 disagree at equal precedence

    def test_codebook_proposal_ledger(self, tmp_path):
        layers = seed_codebooks(tmp_path / "codebooks")
        ledger = ProposalLedger(tmp_path / "ledger", now=lambda: "2026-12-11T12:00:00Z")
        proposal = ledger.propose(
            layer_id="ai26",
            actor="researcher",
            reason="propose updated definition",
            diff_dict={},
        )
        assert proposal.status == "draft"
        reviewed = ledger.advance(proposal.proposal_id, actor="tomi", new_status="reviewed")
        assert reviewed.status == "reviewed"
        approved = ledger.advance(proposal.proposal_id, actor="tomi", new_status="approved")
        assert approved.status == "approved"
        applied = ledger.mark_applied(proposal.proposal_id, actor="tomi")
        assert applied.status == "applied"

    def test_dataset_profile_page_and_export(self, tmp_path):
        frame = sample_frame(40)
        profile = profile_dataframe(frame)
        assert profile.rows == 40
        # i % 3 == 0 for i in 0..39 -> 14 pending, 26 done
        assert profile.analysis_counts == {"done": 26, "pending": 14}
        page1 = page_slice(frame, page=1, page_size=10)
        assert len(page1) == 10
        columns = export_columns(frame)
        assert "source_url" in columns
        # "signifiers" is allowlisted; a non-allowlisted column is refused
        assert "signifiers" in export_columns(frame, requested=["signifiers"])
        with pytest.raises(Exception):
            export_columns(frame, requested=["raw_text"])

    def test_no_llm_no_embeddings_in_domain_imports(self, tmp_path):
        """The MVP flow must run without vector stores or model calls."""
        import sys

        for module in (
            "laclaugpt_visualization.admin_wiki",
            "laclaugpt_visualization.admin_codebooks",
            "laclaugpt_visualization.admin_datasets",
            "laclaugpt_visualization.admin_resolution",
        ):
            mod = __import__(module, fromlist=["*"])
            # importing a domain module must never pull in heavy model stacks
            for forbidden in ("chromadb", "transformers", "sentence_transformers", "torch"):
                assert forbidden not in sys.modules, f"{module} imported {forbidden}"