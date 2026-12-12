"""Tests for entity resolution (issue #346, increment 5)."""

from __future__ import annotations

from pathlib import Path

import pytest

from laclaugpt_visualization.admin_resolution import (
    ResolutionEntry,
    ResolutionError,
    ResolutionStore,
)


def make_store(tmp_path: Path, now: str = "2026-12-11T12:00:00Z") -> ResolutionStore:
    return ResolutionStore(tmp_path, now=lambda: now)


class TestCreateAndList:
    def test_create_and_list(self, tmp_path):
        store = make_store(tmp_path)
        entry = store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            provenance="codebook v6",
            actor="tomi",
            reason="add Finnish label",
        )
        assert entry.entry_id.startswith("res-1-")
        assert entry.term == "populismi"
        assert len(store.list()) == 1
        assert store.list(status="approved")[0].entity_id == "populism"

    def test_audit_trail_on_create(self, tmp_path):
        store = make_store(tmp_path)
        store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            actor="tomi",
            reason="seed",
        )
        actions = store.audit()
        assert len(actions) == 1
        assert actions[0].operation == "create"
        assert actions[0].actor == "tomi"

    def test_invalid_equivalence_rejected(self, tmp_path):
        store = make_store(tmp_path)
        with pytest.raises(ResolutionError, match="equivalence"):
            store.create(
                entity_id="populism",
                term="x",
                equivalence="not-a-type",
                actor="tomi",
                reason="r",
            )

    def test_invalid_term_rejected(self, tmp_path):
        store = make_store(tmp_path)
        with pytest.raises(ResolutionError):
            store.create(
                entity_id="populism",
                term="a:b",
                equivalence="synonym",
                actor="tomi",
                reason="r",
            )

    def test_invalid_entity_id_rejected(self, tmp_path):
        store = make_store(tmp_path)
        with pytest.raises(ResolutionError):
            store.create(
                entity_id="BAD ID",
                term="x",
                equivalence="synonym",
                actor="tomi",
                reason="r",
            )

    def test_persistence(self, tmp_path):
        store = make_store(tmp_path)
        store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            actor="tomi",
            reason="seed",
        )
        reloaded = make_store(tmp_path, now="2026-12-11T13:00:00Z")
        assert len(reloaded.list()) == 1


class TestStatusAndDelete:
    def test_set_status_retires(self, tmp_path):
        store = make_store(tmp_path)
        entry = store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            actor="tomi",
            reason="seed",
        )
        retired = store.set_status(entry.entry_id, new_status="retired", actor="tomi", reason="obsolete")
        assert retired.status == "retired"
        assert len(store.list(status="retired")) == 1
        assert len(store.list(status="approved")) == 0

    def test_status_change_is_audited(self, tmp_path):
        store = make_store(tmp_path)
        entry = store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            actor="tomi",
            reason="seed",
        )
        store.set_status(entry.entry_id, new_status="draft", actor="reviewer", reason="recheck")
        operations = [a.operation for a in store.audit(entry_id=entry.entry_id)]
        assert operations == ["create", "status"]

    def test_delete(self, tmp_path):
        store = make_store(tmp_path)
        entry = store.create(
            entity_id="populism",
            term="populismi",
            equivalence="translation",
            language="fi",
            actor="tomi",
            reason="seed",
        )
        store.delete(entry.entry_id, actor="tomi", reason="remove bad translation")
        assert len(store.list()) == 0
        actions = store.audit(entry_id=entry.entry_id)
        assert actions[-1].operation == "delete"
        assert actions[-1].after == {}

    def test_missing_entry_status_rejected(self, tmp_path):
        store = make_store(tmp_path)
        with pytest.raises(ResolutionError, match="not found"):
            store.set_status("res-99-x", new_status="retired", actor="tomi", reason="r")

    def test_invalid_status_rejected(self, tmp_path):
        store = make_store(tmp_path)
        entry = store.create(
            entity_id="populism",
            term="x",
            equivalence="synonym",
            actor="tomi",
            reason="seed",
        )
        with pytest.raises(ResolutionError, match="invalid status"):
            store.set_status(entry.entry_id, new_status="bogus", actor="tomi", reason="r")


class TestCandidates:
    def setup_store(self, tmp_path) -> ResolutionStore:
        store = make_store(tmp_path)
        store.create(entity_id="populism", term="populism", equivalence="identity", actor="tomi", reason="seed")
        store.create(entity_id="populism", term="populismi", equivalence="translation", language="fi", actor="tomi", reason="seed")
        return store

    def test_exact_match_confidence(self, tmp_path):
        store = self.setup_store(tmp_path)
        hits = store.candidates("POPULISM")
        assert hits[0].reason == "exact term match"
        assert hits[0].confidence == 1.0
        assert hits[0].entity_id == "populism"

    def test_substring_match(self, tmp_path):
        store = self.setup_store(tmp_path)
        hits = store.candidates("pop")
        assert hits
        assert all(hit.confidence < 1.0 for hit in hits)

    def test_retired_entries_not_candidates(self, tmp_path):
        store = self.setup_store(tmp_path)
        for entry in store.list(status="approved"):
            store.set_status(entry.entry_id, new_status="retired", actor="tomi", reason="obsolete")
        assert store.candidates("populism") == []

    def test_empty_query(self, tmp_path):
        store = make_store(tmp_path)
        assert store.candidates("  ") == []


class TestAuditFilter:
    def test_audit_filter_by_entry(self, tmp_path):
        store = make_store(tmp_path)
        a = store.create(entity_id="x", term="a", equivalence="synonym", actor="tomi", reason="r")
        store.create(entity_id="y", term="b", equivalence="synonym", actor="tomi", reason="r")
        entries = store.audit(entry_id=a.entry_id)
        assert len(entries) == 1
        assert entries[0].entry_id == a.entry_id