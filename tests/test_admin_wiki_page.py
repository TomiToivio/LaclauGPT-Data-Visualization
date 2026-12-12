"""Tests for the admin wiki page layer (issue #346, increment 2).

The page is a thin rendering shell over the tested EntityWiki store. We test
the pure helpers and the fail-closed admin gate; we do not drive a live
Streamlit session here.
"""

from __future__ import annotations

import pytest

from laclaugpt_visualization.admin_profile import AdminProfileError
from laclaugpt_visualization.admin_wiki import EntityWiki, WikiError
from laclaugpt_visualization.admin_wiki_page import (
    build_changes,
    build_entity,
    create_entity,
    entity_to_fields,
    open_wiki,
    parse_aliases,
    parse_labels,
    require_admin,
    rollback_entity,
    update_entity,
    wiki_root_for,
)
from laclaugpt_visualization.config import Settings


def make_settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        server_host="127.0.0.1",
        server_port=8501,
        demo_mode=False,
        caller="test",
    )


def sample_fields(**kw):
    fields = dict(
        entity_id="populism",
        canonical_name="Populism",
        entity_type="concept",
        aliases="populismi\npopulismo",
        labels="fi: populismi\nes: populismo",
        description="A political logic, not an ideology.",
        scopes="ai26\nen",
        sources="sources/On_Populist_Reason.pdf",
    )
    fields.update(kw)
    return fields


class TestWikiRoot:
    def test_root_is_under_data_dir(self, tmp_path):
        settings = make_settings(tmp_path)
        root = wiki_root_for(settings)
        assert root == tmp_path / "admin" / "wiki"

    def test_open_wiki_creates_store(self, tmp_path):
        store = open_wiki(make_settings(tmp_path))
        assert isinstance(store, EntityWiki)


class TestFieldHelpers:
    def test_parse_aliases_skips_blank_lines(self):
        assert parse_aliases("a\n\n  b  \n") == ("a", "b")

    def test_parse_labels(self):
        assert parse_labels("fi: populismi\nes: populismo\ngarbage") == {
            "fi": "populismi",
            "es": "populismo",
        }

    def test_build_entity_roundtrip(self):
        entity = build_entity(fields=sample_fields())
        assert entity.entity_id == "populism"
        assert entity.aliases == ("populismi", "populismo")
        assert entity.labels == {"fi": "populismi", "es": "populismo"}
        assert entity.scopes == ("ai26", "en")

    def test_entity_to_fields_roundtrip(self):
        entity = build_entity(fields=sample_fields())
        fields = entity_to_fields(entity)
        assert fields["canonical_name"] == "Populism"
        assert "\n".join(fields["aliases"].splitlines()) == "populismi\npopulismo"
        assert fields["description"].startswith("A political logic")

    def test_build_changes_contains_editable_fields(self):
        changes = build_changes(fields=sample_fields())
        assert changes["canonical_name"] == "Populism"
        assert changes["description"] == "A political logic, not an ideology."
        assert changes["aliases"] == ("populismi", "populismo")


class TestAdminGate:
    def test_require_admin_refuses_outside_admin_mode(self, tmp_path, monkeypatch):
        settings = make_settings(tmp_path)
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "")
        with pytest.raises(AdminProfileError):
            require_admin(settings)

    def test_require_admin_refuses_in_demo_mode(self, tmp_path, monkeypatch):
        settings = make_settings(tmp_path)
        settings = Settings(
            data_dir=tmp_path,
            server_host="127.0.0.1",
            server_port=8501,
            demo_mode=True,
            caller="test",
        )
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "true")
        with pytest.raises(AdminProfileError):
            require_admin(settings)

    def test_require_admin_passes_with_valid_profile(self, tmp_path, monkeypatch):
        settings = make_settings(tmp_path)
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "true")
        # demo_auth reads a configured password/auth-config; stub them to satisfy
        # the admin profile precondition without storing a secret anywhere.
        monkeypatch.setattr(
            "laclaugpt_visualization.admin_wiki_page.configured_password",
            lambda: "configured",
        )
        monkeypatch.setattr(
            "laclaugpt_visualization.admin_wiki_page.auth_config_path",
            lambda: tmp_path / "auth.json",
        )
        require_admin(settings)  # must not raise


class TestPageActions:
    def test_create_and_update_via_page_helpers(self, tmp_path):
        store = open_wiki(make_settings(tmp_path))
        created = create_entity(
            store,
            actor="admin",
            reason="seed",
            fields=sample_fields(),
        )
        assert created.entity_id == "populism"
        updated = update_entity(
            store,
            "populism",
            actor="admin",
            reason="edit",
            fields=sample_fields(description="Updated definition."),
        )
        assert updated.revision == 2
        assert updated.description == "Updated definition."

    def test_rollback_via_page_helper(self, tmp_path):
        store = open_wiki(make_settings(tmp_path))
        create_entity(store, actor="admin", reason="seed", fields=sample_fields())
        update_entity(
            store,
            "populism",
            actor="admin",
            reason="edit",
            fields=sample_fields(description="Changed text."),
        )
        restored = rollback_entity(store, "populism", 1, actor="admin", reason="undo")
        assert restored.description == "A political logic, not an ideology."
        assert restored.revision == 3

    def test_create_error_is_wrapped(self, tmp_path):
        store = open_wiki(make_settings(tmp_path))
        with pytest.raises(WikiError, match="create refused"):
            create_entity(
                store,
                actor="admin",
                reason="seed",
                fields=sample_fields(entity_id="Bad ID!"),
            )