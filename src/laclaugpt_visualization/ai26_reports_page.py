"""Display existing local reports and their links to the filtered evidence."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.research_views import load_reports


def _reports(settings: Settings, frame: pd.DataFrame) -> None:
    """Read published reports from local storage; count only evidence still visible after filtering."""
    reports = load_reports(settings.data_path("reports"))
    if not reports:
        st.info("No locally materialized periodic reports are available yet.")
        return
    labels = [
        f"{item.date.date().isoformat() if item.date else 'undated'} · {item.title}"
        for item in reports
    ]
    report = reports[labels.index(st.selectbox("Periodic report", labels))]
    st.markdown(report.body)
    if report.source_urls:
        linked = (
            frame[frame["source_url"].isin(report.source_urls)]
            if "source_url" in frame
            else frame.iloc[0:0]
        )
        st.caption(f"Evidence links visible in current filtered view: {len(linked)}")
