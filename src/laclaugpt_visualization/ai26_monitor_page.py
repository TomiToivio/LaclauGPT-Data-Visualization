"""Show corpus totals, freshness and descriptive charts for the loaded window."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from laclaugpt_visualization.ai26_database import LiveSnapshot
from laclaugpt_visualization.ai26_research_ux import chart_style, render_corpus_charts
from laclaugpt_visualization.research_views import timeline_counts
from laclaugpt_visualization.transforms import monitor

FRESHNESS_WARNING_HOURS = 6


def _monitor(snapshot: LiveSnapshot, frame: pd.DataFrame) -> None:
    """Report corpus counts separately from the filtered window; charts are descriptive."""
    st.markdown("### Corpus overview")
    st.caption(
        "Collected and analyzed totals refer to all project documents in MongoDB. "
        "Charts and filters use only the most recently loaded records; the window "
        f"is capped at {snapshot.page_size:,} per collection and is not a representative sample."
    )
    totals = st.columns(3)
    totals[0].metric(
        "Collected records · corpus",
        snapshot.counts["records"],
        help="Project-wide collected source records in MongoDB.",
    )
    totals[1].metric(
        "Stored analyses · corpus",
        snapshot.counts["analyzed"],
        help="Project-wide durable result documents, including possible reruns of a source.",
    )
    totals[2].metric(
        "Filtered records · loaded window",
        len(frame),
        help="Current view after filters. This is the denominator for the charts below.",
    )
    if snapshot.counts["records"]:
        st.caption(
            f"Storage ratio: {snapshot.counts['analyzed']:,} analysis results / "
            f"{snapshot.counts['records']:,} collected records. "
            "This is not unique-source coverage because a source may have multiple analyses."
        )
    with st.expander("Operational details and data coverage"):
        st.caption(
            f"Loaded up to {snapshot.page_size:,} documents per collection. "
            f"Database query: {snapshot.query_ms} ms. Legacy processing entries: "
            f"{snapshot.counts['processing']:,}; legacy failures in page: "
            f"{len(snapshot.failures):,}. Multiple versions of an analysis can "
            "exist for one source, so stored analyses are not unique sources."
        )
    if snapshot.analyzed_age_hours is None:
        st.warning(
            "Analysis freshness unavailable: no durable analysis result with a valid timestamp was found."
        )
    elif snapshot.analyzed_age_hours >= FRESHNESS_WARNING_HOURS:
        st.warning(
            f"Analysis is stale: newest visible stored analysis is {snapshot.analyzed_age_hours:.1f} hours old "
            f"({snapshot.newest_analyzed_at}). Inspect the worker before concluding the pipeline stopped."
        )
    else:
        st.caption(
            f"Analysis freshness: newest analyzed record is {snapshot.analyzed_age_hours:.1f} "
            f"hours old ({snapshot.newest_analyzed_at})."
        )
    render_corpus_charts(frame)
    values = monitor(frame)
    timeline = timeline_counts(frame)
    if not timeline.empty:
        st.markdown("#### Records across time")
        st.caption("Source, collection, analysis and event clocks describe different timestamps.")
        st.plotly_chart(
            chart_style(
                px.line(
                    timeline,
                    x="period",
                    y="documents",
                    color="time_kind",
                    markers=True,
                    labels={"period": "Date", "documents": "Records", "time_kind": "Clock"},
                )
            ),
            width="stretch",
        )
    # Side by side rather than stacked: formations, signifiers and actors are read as a set, and
    # three full-width charts meant three scrolls to compare them.
    for column, (key, title) in zip(
        st.columns(3),
        (("formations", "Formations"), ("signifiers", "Signifiers"), ("actors", "Actors")),
        strict=True,
    ):
        table = values[key]
        column.markdown(f"#### {title}")
        if not isinstance(table, pd.DataFrame) or table.empty:
            # main's wording (#290): name what is missing from *this window*, not "none".
            column.caption(f"No {title.lower()} in the current filtered window.")
            continue
        column.plotly_chart(
            chart_style(
                px.bar(table.head(12).iloc[::-1], x="count", y=table.columns[0], orientation="h")
            ),
            width="stretch",
            height=340,
        )
