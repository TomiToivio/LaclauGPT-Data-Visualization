"""Tests for the entity wiki core (issue #346, increment 1)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from laclaugpt_visualization.admin_wiki import (
    ENTITY_TYPES,
    Entity,
    EntityWiki,
    Relation,
    WikiError,
)


def make_wiki(tmp_path: Path, now: str = "2026-12-11T12:00:00Z") -> EntityWiki:
    store = EntityWiki(tmp_path, now=lambda: now)
    return store


def sample_entity(**kw) -> Entity:
    base = dict(
        entity_id="populism",
        canonical_name="Populism",
        entity_type="concept",
        aliases=("populismi", "populismo"),
        labels={"fi": "populismi", "es": "populismo"},
        description="A political logic, not an ideology.",
        scopes=("ai26", "en"),
        sources=("sources/On_Populist_Reason.pdf",),
    )
    base.update(kw)
    return Entity(**base)


class TestCreateAndGet:
    def test_create_then_get_roundtrip(self, tmp_path):
        store = make_wiki(tmp_path)
        created = store.create(sample_entity(), actor="tomi", reason="seed")
        assert created.revision == 1
        loaded = store.get("populism")
        assert loaded is not None
        assert loaded.entity_id == "populism"
        assert loaded.canonical_name == "Populism"
        assert loaded.created_at == "2026-12-11T12:00:00Z"
        assert loaded.labels == {"fi": "populismi", "es": "populismo"}

    def test_duplicate_id_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        with pytest.raises(WikiError, match="already exists"):
            store.create(sample_entity(), actor="tomi")

    def test_missing_entity_returns_none(self, tmp_path):
        store = make_wiki(tmp_path)
        assert store.get("nope") is None

    def test_invalid_id_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        with pytest.raises(WikiError, match="entity_id"):
            store.get("UPPER CASE!")

    def test_empty_canonical_name_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        with pytest.raises(WikiError):
            store.create(sample_entity(canonical_name="  "), actor="tomi")

    def test_invalid_type_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        with pytest.raises(WikiError):
            store.create(sample_entity(entity_type="banana"), actor="tomi")


class TestExactLookup:
    def test_exact_lookup_by_canonical_name(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        assert store.exact_lookup("Populism").entity_id == "populism"

    def test_exact_lookup_by_alias_case_insensitive(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        assert store.exact_lookup("POPULISMI").entity_id == "populism"

    def test_exact_lookup_miss_returns_none(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        assert store.exact_lookup("nothing-here") is None

    def test_exact_lookup_works_without_embeddings(self, tmp_path):
        # The acceptance criterion: exact lookup must work without LLM/embeddings.
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        assert store.exact_lookup("populismo").entity_id == "populism"


class TestListAndSearch:
    def test_list_by_type(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        store.create(
            sample_entity(
                entity_id="lacey",
                canonical_name="Lacey",
                entity_type="person",
                aliases=(),
                scopes=("ai26",),
            ),
            actor="tomi",
        )
        concepts = store.list_entities(entity_type="concept")
        persons = store.list_entities(entity_type="person")
        assert [e.entity_id for e in concepts] == ["populism"]
        assert [e.entity_id for e in persons] == ["lacey"]

    def test_list_by_scope(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        store.create(
            sample_entity(
                entity_id="hegemonia",
                canonical_name="Hegemony",
                aliases=(),
                scopes=("ai26", "fi"),
            ),
            actor="tomi",
        )
        assert [e.entity_id for e in store.list_entities(scope="fi")] == ["hegemonia"]
        assert len(store.list_entities(scope="en")) == 1

    def test_search_substring(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        hits = store.search("political logic")
        assert [e.entity_id for e in hits] == ["populism"]


class TestUpdateAndRevisionHistory:
    def test_update_increments_revision_and_records_before_after(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi", reason="seed")
        updated = store.update(
            "populism",
            actor="researcher",
            reason="clarify definition",
            changes={"description": "A political logic in the Laclauian sense."},
        )
        assert updated.revision == 2
        history = store.revisions("populism")
        assert len(history) == 2
        assert history[-1].actor == "researcher"
        assert history[-1].reason == "clarify definition"
        assert history[-1].before["description"] == "A political logic, not an ideology."
        assert history[-1].after["description"] == "A political logic in the Laclauian sense."

    def test_update_aliases(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        updated = store.update(
            "populism",
            actor="tomi",
            reason="add alias",
            changes={"aliases": ("populismi", "populismo", "populism")},
        )
        assert "populism" in updated.aliases
        assert store.exact_lookup("populism").entity_id == "populism"

    def test_update_unknown_field_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        with pytest.raises(WikiError, match="read-only"):
            store.update(
                "populism",
                actor="tomi",
                reason="x",
                changes={"entity_id": "p2"},
            )

    def test_update_missing_entity_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        with pytest.raises(WikiError, match="not found"):
            store.update(
                "nope",
                actor="tomi",
                reason="x",
                changes={"description": "y"},
            )


class TestRollback:
    def test_rollback_restores_past_revision(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi", reason="seed")
        store.update(
            "populism",
            actor="tomi",
            reason="edit",
            changes={"description": "Changed text."},
        )
        restored = store.rollback("populism", 1, actor="tomi", reason="undo bad edit")
        assert restored.description == "A political logic, not an ideology."
        assert restored.revision == 3
        history = store.revisions("populism")
        assert len(history) == 3
        # A supplied reason is recorded verbatim; the default label applies only
        # when the caller does not explain the rollback.
        assert history[-1].reason == "undo bad edit"

        store.rollback("populism", 2, actor="tomi")
        assert store.revisions("populism")[-1].reason == "rollback to revision 2"

    def test_rollback_missing_revision_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        with pytest.raises(WikiError, match="revision 99 not found"):
            store.rollback("populism", 99, actor="tomi", reason="x")

    def test_rollback_no_history_rejected(self, tmp_path):
        store = make_wiki(tmp_path)
        with pytest.raises(WikiError, match="no revision history"):
            store.rollback("nope", 1, actor="tomi", reason="x")


class TestPersistence:
    def test_files_are_canonical_and_diffable(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        # canonical record exists as one JSON file per entity
        entity_file = tmp_path / "wiki" / "entities" / "populism.json"
        assert entity_file.exists()
        data = json.loads(entity_file.read_text(encoding="utf-8"))
        assert data["canonical_name"] == "Populism"
        assert "revision" in data
        # audit trail is append-only JSONL
        revisions_file = tmp_path / "wiki" / "revisions" / "populism.jsonl"
        assert revisions_file.exists()
        assert len(revisions_file.read_text(encoding="utf-8").splitlines()) == 1

    def test_reload_from_disk(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(sample_entity(), actor="tomi")
        store2 = EntityWiki(tmp_path, now=lambda: "2026-12-11T13:00:00Z")
        loaded = store2.get("populism")
        assert loaded is not None
        assert loaded.canonical_name == "Populism"

    def test_relations_roundtrip(self, tmp_path):
        store = make_wiki(tmp_path)
        store.create(
            sample_entity(
                relations=(
                    Relation(
                        target_id="hegemonia",
                        relation_type="is_basis_of",
                        note="articulation",
                        sources=("sources/On_Populist_Reason.pdf",),
                    ),
                )
            ),
            actor="tomi",
        )
        loaded = store.get("populism")
        assert loaded is not None
        assert len(loaded.relations) == 1
        assert loaded.relations[0].target_id == "hegemonia"
        assert loaded.relations[0].relation_type == "is_basis_of"


class TestContract:
    def test_entity_types_are_explicit(self):
        assert "concept" in ENTITY_TYPES
        assert "signifier" in ENTITY_TYPES
        assert "person" in ENTITY_TYPES
        assert "organization" in ENTITY_TYPES
        assert "method" in ENTITY_TYPES