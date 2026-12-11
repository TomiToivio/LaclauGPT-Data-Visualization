"""Admin codebooks page (issue #346, increment 3).

Thin Streamlit layer over the codebook layer model and proposal ledger.
Same fail-closed rule as the wiki page: renders only inside the private
admin profile. Read-only by default; edits enter the reviewable proposal
ledger and a human actor advances them.
"""

from __future__ import annotations

from pathlib import Path

from laclaugpt_visualization.admin_codebooks import (
    CodebookError,
    CodebookLayer,
    ProposalLedger,
    effective_view,
    layer_diff,
    load_codebook_layer,
)
from laclaugpt_visualization.admin_profile import AdminProfileError, is_admin_mode, validate_admin_profile
from laclaugpt_visualization.admin_wiki_page import require_admin  # same fail-closed rule
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.demo_auth import auth_config_path, configured_password


def codebooks_root_for(settings: Settings) -> Path:
    """Where approved codebook layers are read from for this deployment."""
    return settings.data_path("admin", "codebooks")


def ledger_root_for(settings: Settings) -> Path:
    return settings.data_path("admin", "codebooks", "proposals")


def open_ledger(settings: Settings) -> ProposalLedger:
    return ProposalLedger(ledger_root_for(settings))


def load_layers(settings: Settings) -> list[CodebookLayer]:
    root = codebooks_root_for(settings)
    layers: list[CodebookLayer] = []
    if not root.exists():
        return layers
    for path in sorted(root.glob("*.yaml")) + sorted(root.glob("*.yml")):
        try:
            layers.append(load_codebook_layer(path))
        except CodebookError:
            continue  # inspector never crashes on one bad layer
    return layers


def render_admin_codebooks(settings: Settings) -> None:
    """Streamlit page for the private admin dashboard (issue #346 §2)."""
    import streamlit as st

    try:
        require_admin(settings)
    except AdminProfileError as exc:
        st.error(str(exc))
        return

    st.markdown("#### Codebook layers and effective view")
    st.caption(
        "Approved codebook layers are shown with origins and conflicts. "
        "Edits are reviewable proposals; a human actor advances them."
    )

    layers = load_layers(settings)
    if not layers:
        st.info(
            "No codebook layers found under "
            f"`{codebooks_root_for(settings)}`. Place approved YAML layers there "
            "(id, version, entries mapping) to inspect them."
        )
    else:
        order = [layer.layer_id for layer in layers]
        st.caption(f"Layer order (first wins): {', '.join(order)}")
        for layer in layers:
            with st.expander(f"Layer {layer.layer_id} (v{layer.version or '?'})"):
                st.caption(f"Path: {layer.path}")
                st.caption(f"Fingerprint: {layer.fingerprint}")
                st.json(layer.entries)

        view = effective_view(layers, layer_order=order)
        st.markdown("#### Effective view")
        st.json(view.as_mapping())
        conflicts = view.conflicts()
        if conflicts:
            st.warning(
                "Conflicting definitions at equal precedence: "
                + ", ".join(f"{c.key} (also in {', '.join(c.conflicting_layers)})" for c in conflicts)
            )
        else:
            st.success("No conflicting definitions among layers.")

        if len(layers) >= 2:
            last, previous = layers[-1], layers[-2]
            diff = layer_diff(previous, last)
            st.markdown(f"#### Diff: `{previous.layer_id}` → `{last.layer_id}`")
            st.json(diff.summary())

    st.markdown("#### Proposal ledger")
    ledger = open_ledger(settings)
    for proposal in reversed(ledger.list()):
        st.markdown(
            f"**{proposal.proposal_id}** · layer `{proposal.layer_id}` · "
            f"`{proposal.status}` · {proposal.actor} — {proposal.reason}"
        )
        with st.expander(f"Diff of {proposal.proposal_id}", expanded=False):
            st.json(proposal.diff)

    st.markdown("##### New proposal")
    target = st.selectbox("Target layer", [layer.layer_id for layer in layers] if layers else [""])
    reason = st.text_input("Reason", key="admin_codebooks_reason")
    entry_key = st.text_input("Entry key", key="admin_codebooks_key")
    new_value = st.text_area("New value", key="admin_codebooks_value")
    if st.button("Propose edit", key="admin_codebooks_propose"):
        if not target or not entry_key:
            st.warning("Choose a target layer and entry key.")
        else:
            try:
                proposal = ledger.propose(
                    layer_id=target,
                    actor=settings.caller or "admin",
                    reason=reason or "proposal via admin codebooks",
                    diff_dict={"entry_key": entry_key, "new_value": new_value},
                )
                st.success(f"Proposal {proposal.proposal_id} created (draft).")
            except CodebookError as exc:
                st.error(str(exc))