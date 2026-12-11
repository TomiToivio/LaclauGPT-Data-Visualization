"""Admin entity-resolution page (issue #346, increment 5).

Thin Streamlit layer over the resolution store: list entries, candidates for
a term, create new synonym/translation records, change status, and view the
audit trail. Same fail-closed admin gate as the other admin pages.
"""

from __future__ import annotations

import pandas as pd

from laclaugpt_visualization.admin_profile import AdminProfileError
from laclaugpt_visualization.admin_resolution import (
    EQUIVALENCE_TYPES,
    ResolutionError,
    ResolutionStore,
)
from laclaugpt_visualization.admin_wiki_page import require_admin
from laclaugpt_visualization.config import Settings


def resolution_root_for(settings: Settings):
    return settings.data_path("admin", "resolution")


def open_resolution(settings: Settings) -> ResolutionStore:
    return ResolutionStore(resolution_root_for(settings))


def render_admin_resolution(settings: Settings) -> None:
    """Streamlit page for the private admin dashboard (issue #346 §5)."""
    import streamlit as st

    try:
        require_admin(settings)
    except AdminProfileError as exc:
        st.error(str(exc))
        return

    store = open_resolution(settings)
    st.markdown("#### Entity resolution")
    st.caption(
        "Aliases, synonyms and translations are stored separately from the wiki, "
        "actor-tracked, and never silently merged. Identity, synonymy and "
        "translation are explicit record types."
    )

    status = st.selectbox("Status filter", ["approved", "draft", "retired", "all"], key="admin_res_status")
    entries = store.list(status=None if status == "all" else status)
    if entries:
        st.dataframe(
            pd.DataFrame([entry.to_dict() for entry in entries]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("No entries in this status.")

    with st.expander("Candidate lookup", expanded=False):
        term = st.text_input("Term", key="admin_res_term")
        if term.strip():
            hits = store.candidates(term)
            if not hits:
                st.info("No approved candidates.")
            else:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "entry_id": hit.entry_id,
                                "entity_id": hit.entity_id,
                                "term": hit.term,
                                "equivalence": hit.equivalence,
                                "reason": hit.reason,
                                "confidence": hit.confidence,
                            }
                            for hit in hits
                        ]
                    ),
                    use_container_width=True,
                    hide_index=True,
                )

    with st.expander("New entry", expanded=False):
        entity_id = st.text_input("Stable entity id", key="admin_res_entity")
        new_term = st.text_input("Term", key="admin_res_term_new")
        equivalence = st.selectbox("Equivalence", EQUIVALENCE_TYPES, key="admin_res_equiv")
        language = st.text_input("Language (BCP-47, optional)", key="admin_res_lang")
        provenance = st.text_input("Provenance (optional)", key="admin_res_prov")
        reason = st.text_input("Reason", key="admin_res_reason")
        if st.button("Create entry", key="admin_res_create"):
            try:
                entry = store.create(
                    entity_id=entity_id,
                    term=new_term,
                    equivalence=equivalence,
                    language=language,
                    provenance=provenance,
                    actor=settings.caller or "admin",
                    reason=reason or "new resolution entry",
                )
                st.success(f"Created {entry.entry_id}")
            except ResolutionError as exc:
                st.error(str(exc))

    with st.expander("Audit trail", expanded=False):
        actions = store.audit()
        if not actions:
            st.caption("No actions recorded.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "action_id": a.action_id,
                            "entry_id": a.entry_id,
                            "actor": a.actor,
                            "operation": a.operation,
                            "reason": a.reason,
                            "timestamp": a.timestamp,
                        }
                        for a in reversed(actions)
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )