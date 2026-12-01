"""Render canonical descriptive distributions and source-linked overlap."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from laclaugpt_visualization.ai26_research_ux import render_distribution, render_overlap
from laclaugpt_visualization.canonical_explore import canonical_explore


def _explore(frame: pd.DataFrame) -> None:
    """Display canonical distributions and overlap; report unavailable views rather than inferring values."""
    if frame.empty:
        st.info("No records match the current filters.")
        return

    try:
        with st.spinner("Building canonical Explore views…"):
            views = canonical_explore(frame)
    except (KeyError, TypeError, ValueError) as exc:
        st.error(f"Explore view could not be built: {exc}")
        return

    timeline = views["timeline"]
    st.markdown("#### Timeline")
    if timeline.empty:
        st.info("No canonical timestamps are available in the current view.")
    else:
        st.plotly_chart(
            px.line(
                timeline,
                x="period",
                y="documents",
                color="time_kind",
                markers=True,
                title="Source, collection, analysis and event clocks",
            ),
            width="stretch",
        )

    for target in ("formations", "topics", "entities", "signifiers"):
        st.markdown(f"#### {target.title()}")
        render_distribution(frame, views[target], target, target.title())

    st.markdown("#### Formation × signifier")
    render_overlap(frame, views["formation_signifier"])
