"""Admin wiki page (issue #346, increment 2).

A thin Streamlit layer over :class:`admin_wiki.EntityWiki`. All domain rules
live in the store (validated, audited, repository-backed); this module only
renders it inside the private admin profile.

Fail-closed rule: the page refuses to render unless the process is in admin
mode and the admin profile is valid. Rendering the wiki outside the admin
profile would expose the editing surface as a regular dashboard tab, which is
exactly the failure mode ``admin_profile.py`` exists to prevent.

No LLM, no embeddings, no network. Exact lookup is a file read.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from laclaugpt_visualization.admin_profile import (
    AdminProfileError,
    is_admin_mode,
    validate_admin_profile,
)
from laclaugpt_visualization.admin_wiki import Entity, EntityWiki, WikiError
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.demo_auth import auth_config_path, configured_password

WIKI_ENTITY_TYPES = (
    "concept",
    "signifier",
    "person",
    "organization",
    "place",
    "material_object",
    "theory",
    "method",
)


def wiki_root_for(settings: Settings) -> Path:
    """Where the wiki lives for this deployment (under the app data dir)."""
    return settings.data_path("admin", "wiki")


def open_wiki(settings: Settings) -> EntityWiki:
    return EntityWiki(wiki_root_for(settings))


def require_admin(settings: Settings) -> None:
    """Fail closed unless this process is a valid admin profile.

    Raises :class:`AdminProfileError` when the page must not render.
    """
    if not is_admin_mode():
        raise AdminProfileError(
            "Admin wiki requires LACLAUGPT_VIS_ADMIN_MODE=true; refusing to render "
            "an editing surface outside the private admin profile."
        )
    validate_admin_profile(
        host=settings.server_host,
        port=settings.server_port,
        demo_mode=settings.demo_mode,
        password_configured=bool(configured_password()),
        auth_config_configured=auth_config_path() is not None,
    )


# ---- pure helpers (testable without a live Streamlit session) ----

def entity_to_fields(entity: Entity) -> dict[str, Any]:
    """Flatten an entity into the editable form fields."""
    return {
        "entity_id": entity.entity_id,
        "canonical_name": entity.canonical_name,
        "entity_type": entity.entity_type,
        "aliases": "\n".join(entity.aliases),
        "labels": "\n".join(f"{lang}: {label}" for lang, label in sorted(entity.labels.items())),
        "description": entity.description,
        "scopes": "\n".join(entity.scopes),
        "sources": "\n".join(entity.sources),
    }


def parse_aliases(raw: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in raw.splitlines() if part.strip())


def parse_labels(raw: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        lang, _, label = line.partition(":")
        lang = lang.strip()
        if lang and label.strip():
            labels[lang] = label.strip()
    return labels


def build_entity(*, fields: dict[str, Any]) -> Entity:
    """Build an Entity from form fields (used by create)."""
    return Entity(
        entity_id=fields["entity_id"].strip(),
        canonical_name=fields["canonical_name"].strip(),
        entity_type=fields["entity_type"].strip(),
        aliases=parse_aliases(fields.get("aliases") or ""),
        labels=parse_labels(fields.get("labels") or ""),
        description=(fields.get("description") or "").strip(),
        scopes=parse_aliases(fields.get("scopes") or ""),
        sources=parse_aliases(fields.get("sources") or ""),
    )


def build_changes(*, fields: dict[str, Any]) -> dict[str, Any]:
    """Diff the editable fields into an update-changes dict (skips unchanged)."""
    changes: dict[str, Any] = {}
    if fields.get("canonical_name", "").strip():
        changes["canonical_name"] = fields["canonical_name"].strip()
    if fields.get("entity_type", "").strip():
        changes["entity_type"] = fields["entity_type"].strip()
    changes["aliases"] = parse_aliases(fields.get("aliases") or "")
    changes["labels"] = parse_labels(fields.get("labels") or "")
    changes["description"] = (fields.get("description") or "").strip()
    changes["scopes"] = parse_aliases(fields.get("scopes") or "")
    changes["sources"] = parse_aliases(fields.get("sources") or "")
    return changes


def create_entity(store: EntityWiki, *, actor: str, fields: dict[str, Any], reason: str) -> Entity:
    try:
        return store.create(build_entity(fields=fields), actor=actor, reason=reason)
    except WikiError as exc:
        raise WikiError(f"create refused: {exc}") from exc


def update_entity(
    store: EntityWiki,
    entity_id: str,
    *,
    actor: str,
    reason: str,
    fields: dict[str, Any],
) -> Entity:
    try:
        return store.update(
            entity_id,
            actor=actor,
            reason=reason,
            changes=build_changes(fields=fields),
        )
    except WikiError as exc:
        raise WikiError(f"update refused: {exc}") from exc


def rollback_entity(
    store: EntityWiki,
    entity_id: str,
    revision: int,
    *,
    actor: str,
    reason: str = "",
) -> Entity:
    try:
        return store.rollback(entity_id, revision, actor=actor, reason=reason)
    except WikiError as exc:
        raise WikiError(f"rollback refused: {exc}") from exc


def render_admin_wiki(settings: Settings) -> None:
    """Streamlit page for the private admin dashboard (issue #346 §1).

    Imported lazily so the module stays importable in headless tests.
    """
    import streamlit as st

    try:
        require_admin(settings)
    except AdminProfileError as exc:
        st.error(str(exc))
        return

    store = open_wiki(settings)
    st.markdown("#### Entity wiki")
    st.caption(
        "Repository-backed canonical entities. Exact lookup needs no embeddings or LLM; "
        "every edit is audited (actor, timestamp, before/after, reason) and recoverable."
    )

    with st.expander("Exact lookup", expanded=False):
        needle = st.text_input("Name or alias", key="admin_wiki_lookup")
        if needle.strip():
            hit = store.exact_lookup(needle)
            if hit is None:
                st.info("No entity with that exact name or alias.")
            else:
                st.json(entity_to_fields(hit))

    with st.expander("Create entity", expanded=False):
        entity_id = st.text_input("Stable id (a-z0-9._:-)", key="admin_wiki_new_id")
        canonical_name = st.text_input("Canonical name", key="admin_wiki_new_name")
        entity_type = st.selectbox("Type", WIKI_ENTITY_TYPES, key="admin_wiki_new_type")
        aliases = st.text_area("Aliases (one per line)", key="admin_wiki_new_aliases")
        labels = st.text_area("Labels (lang: label per line)", key="admin_wiki_new_labels")
        description = st.text_area("Description", key="admin_wiki_new_description")
        scopes = st.text_area("Scopes (project/language/arena, one per line)", key="admin_wiki_new_scopes")
        sources = st.text_area("Sources (one per line)", key="admin_wiki_new_sources")
        reason = st.text_input("Reason for creation", key="admin_wiki_new_reason")
        if st.button("Create entity", key="admin_wiki_create"):
            try:
                created = create_entity(
                    store,
                    actor=settings.caller or "admin",
                    reason=reason or "create via admin wiki",
                    fields={
                        "entity_id": entity_id,
                        "canonical_name": canonical_name,
                        "entity_type": entity_type,
                        "aliases": aliases,
                        "labels": labels,
                        "description": description,
                        "scopes": scopes,
                        "sources": sources,
                    },
                )
                st.success(f"Created {created.entity_id} (revision {created.revision})")
            except WikiError as exc:
                st.error(str(exc))

    entities = store.list_entities()
    if entities:
        ids = sorted(e.entity_id for e in entities)
        selected = st.selectbox("Select entity", ids, key="admin_wiki_select")
        current = store.get(selected) if selected else None
        st.divider()
        if current is not None:
            st.json(entity_to_fields(current))
            with st.expander("Edit", expanded=False):
                canonical = st.text_input("Canonical name", value=current.canonical_name, key="admin_wiki_edit_name")
                etype = st.selectbox("Type", WIKI_ENTITY_TYPES, index=WIKI_ENTITY_TYPES.index(current.entity_type) if current.entity_type in WIKI_ENTITY_TYPES else 0, key="admin_wiki_edit_type")
                ealiases = st.text_area("Aliases (one per line)", value="\n".join(current.aliases), key="admin_wiki_edit_aliases")
                elabels = st.text_area("Labels (lang: label)", value="\n".join(f"{k}: {v}" for k, v in sorted(current.labels.items())), key="admin_wiki_edit_labels")
                edesc = st.text_area("Description", value=current.description, key="admin_wiki_edit_desc")
                escopes = st.text_area("Scopes (one per line)", value="\n".join(current.scopes), key="admin_wiki_edit_scopes")
                esources = st.text_area("Sources (one per line)", value="\n".join(current.sources), key="admin_wiki_edit_sources")
                ereason = st.text_input("Reason for edit", key="admin_wiki_edit_reason")
                if st.button("Save edit", key="admin_wiki_save"):
                    try:
                        updated = update_entity(
                            store,
                            current.entity_id,
                            actor=settings.caller or "admin",
                            reason=ereason or "edit via admin wiki",
                            fields={
                                "canonical_name": canonical,
                                "entity_type": etype,
                                "aliases": ealiases,
                                "labels": elabels,
                                "description": edesc,
                                "scopes": escopes,
                                "sources": esources,
                            },
                        )
                        st.success(f"Updated {updated.entity_id} (revision {updated.revision})")
                    except WikiError as exc:
                        st.error(str(exc))
            with st.expander("Revision history", expanded=False):
                history = store.revisions(current.entity_id)
                if not history:
                    st.caption("No revisions recorded.")
                for rev in reversed(history):
                    st.markdown(
                        f"**r{rev.revision}** ({rev.timestamp}) by {rev.actor} — {rev.reason}"
                    )
                target = st.number_input(
                    "Rollback to revision",
                    min_value=1,
                    max_value=max((r.revision for r in history), default=1),
                    value=max((r.revision for r in history), default=1),
                    key="admin_wiki_rollback_target",
                )
                rreason = st.text_input("Reason for rollback", key="admin_wiki_rollback_reason")
                if st.button("Rollback", key="admin_wiki_rollback"):
                    try:
                        restored = rollback_entity(
                            store,
                            current.entity_id,
                            int(target),
                            actor=settings.caller or "admin",
                            reason=rreason or f"rollback to revision {target}",
                        )
                        st.success(f"Rolled back to {restored.revision}")
                    except WikiError as exc:
                        st.error(str(exc))
    else:
        st.caption("No entities yet — create the first one above.")