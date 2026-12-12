"""Admin datasets page (issue #346, increment 4).

Thin Streamlit layer over the dataset profile/export domain. Read-only:
dataset browser shows schema, stage completeness, duplicates and a bounded
paged preview, plus allowlisted exports. Same fail-closed admin gate as the
wiki and codebooks pages.
"""

from __future__ import annotations

import pandas as pd

from laclaugpt_visualization.admin_datasets import (
    ExportError,
    export_csv,
    export_jsonl,
    page_count,
    page_slice,
    profile_dataframe,
)
from laclaugpt_visualization.admin_profile import AdminProfileError
from laclaugpt_visualization.admin_wiki_page import require_admin
from laclaugpt_visualization.config import Settings


def render_admin_datasets(settings: Settings, frame: pd.DataFrame | None = None) -> None:
    """Streamlit page for the private admin dashboard (issue #346 §3)."""
    import streamlit as st

    try:
        require_admin(settings)
    except AdminProfileError as exc:
        st.error(str(exc))
        return

    if frame is None or frame.empty:
        st.info("No dataframe is loaded in this deployment. Load or configure a dataset first.")
        return

    st.markdown("#### Dataset browser")
    profile = profile_dataframe(frame)
    st.markdown(f"**{profile.rows} rows** · {len(profile.columns)} columns")
    st.json(
        {
            "rows": profile.rows,
            "duplicate_source_urls": profile.duplicate_source_urls,
            "analysis_counts": profile.analysis_counts,
        }
    )

    with st.expander("Stages (completeness)", expanded=False):
        st.dataframe(
            pd.DataFrame([stage.to_dict() for stage in profile.stages]),
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("Schema", expanded=False):
        st.dataframe(
            pd.DataFrame([column.to_dict() for column in profile.columns]),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("#### Bounded preview")
    total_pages = page_count(frame)
    page = st.number_input(
        "Page",
        min_value=1,
        max_value=max(total_pages, 1),
        value=1,
        key="admin_datasets_page",
    )
    preview = page_slice(frame, page=page)
    st.dataframe(preview, use_container_width=True, hide_index=True)
    st.caption(f"Page {page} / {total_pages}")

    st.markdown("#### Allowlisted export")
    try:
        csv_text = export_csv(frame)
        st.download_button(
            "Download CSV (allowlisted columns, bounded)",
            csv_text,
            file_name="admin-dataset-export.csv",
            mime="text/csv",
        )
        jsonl_text = export_jsonl(frame)
        st.download_button(
            "Download JSONL (allowlisted columns, bounded)",
            jsonl_text,
            file_name="admin-dataset-export.jsonl",
            mime="application/x-ndjson",
        )
    except ExportError as exc:
        st.error(f"Export refused: {exc}")