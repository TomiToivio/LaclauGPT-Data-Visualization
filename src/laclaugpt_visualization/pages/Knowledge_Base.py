"""Knowledge base — researcher guide, change ledger and sync state (#330).

Read-only surface for the private deployment. The knowledge base itself is
edited through the two-phase flow in #330; this page shows the canonical guide,
a searchable history, the current revision and checksum sync so a researcher
can see what is deployed without creating a duplicate store.
"""

from __future__ import annotations

import streamlit as st

from laclaugpt_visualization.demo_auth import require_login
from laclaugpt_visualization.demo_guard import require_research_surface
from laclaugpt_visualization.knowledge_base import (
    CHECKSUM_REL,
    LEDGER_REL,
    checksum_report,
    file_stamp,
    load_guide,
    load_ledger,
    resolve_kb_root,
    revision,
)

# Issue #342: a public demo copy must not serve a research workbench page.
require_research_surface()

st.set_page_config(page_title="LaclauGPT Knowledge Base", layout="wide")
require_login()

st.title("Knowledge base")
st.caption(
    "Ontology, codebooks, cited facts, entity normalization, aliases/translations, tags, "
    "profiles and shared non-secret settings. Read-only here: every change goes through "
    "the two-phase flow registered in issue #330."
)

root = resolve_kb_root()
if root is None:
    st.error(
        "Knowledge-base checkout not found. Set `LACLAUGPT_KB_ROOT` (or "
        "`LACLAUGPT_PRIVATE_ROOT`) to the private repository that contains `knowledge_base/`."
    )
    st.stop()

guide = load_guide(root)
entries = load_ledger(root)
report = checksum_report(root)

meta_cols = st.columns(3)
meta_cols[0].metric("Revision", revision(root))
meta_cols[1].metric("Ledger batches", len(entries))
meta_cols[2].metric("Manifest", report.summary)

if report.ok:
    st.success(f"Checksums match the manifest ({report.checked} files).")
else:
    st.warning(
        "Checksums do not match the manifest — a change may be deployed without a "
        "ledger entry or manifest update."
    )
    if report.mismatched:
        st.write("Changed files:", ", ".join(report.mismatched))
    if report.missing:
        st.write("Missing files:", ", ".join(report.missing))

st.caption(
    f"Guide: {file_stamp(root, 'knowledge_base/README.md')} · "
    f"Ledger: {file_stamp(root, LEDGER_REL)} · Manifest: {file_stamp(root, CHECKSUM_REL)} · "
    "[issue #330](https://github.com/TomiToivio/LaclauGPT-Private/issues/330)"
)

guide_tab, ledger_tab, process_tab = st.tabs(["Researcher guide", "Change history", "Change process"])

with guide_tab:
    if guide is None:
        st.info("No guide file found in the knowledge-base checkout.")
    else:
        text, source = guide
        st.caption(f"Source: `{source.relative_to(root)}`")
        st.markdown(text)

with ledger_tab:
    if not entries:
        st.info("No ledger entries found.")
    else:
        needle = st.text_input("Search batches (title, status or timestamp)", key="kb_ledger_filter")
        visible = [entry for entry in entries if entry.matches(needle)]
        st.caption(f"{len(visible)} of {len(entries)} batch(es) shown, newest first.")
        st.dataframe(
            [
                {"utc": entry.stamp, "batch": entry.title, "status": entry.status}
                for entry in visible
            ],
            hide_index=True,
            use_container_width=True,
        )

with process_tab:
    st.markdown(
        """
**Two-phase flow (proposed → approved → deployed).**

1. **Proposed** — a comment on issue #330 (plus a branch/PR when the change is code or
   files) with before/after revision and rationale. Nothing is applied silently.
2. **Approved** — human review by the owner or a nominated reviewer. Locked core
   methods and privacy restrictions remain binding.
3. **Deployed** — merged, checksums regenerated, this page synchronized, backup
   coverage confirmed.

**Recovery.** Run `bash knowledge_base/verify_restore.sh` for the manifest check; an
offsite restore is only proven by materializing the approved revision in isolation and
running it there with `--require-payloads`. Record the backup ID and result under #330
and #300.

**Editing here is deliberately absent.** The dashboard does not write to the knowledge
base; a second editor would create a second store and bypass review.
        """
    )
