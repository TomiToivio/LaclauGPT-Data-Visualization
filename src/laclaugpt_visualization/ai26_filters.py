"""Build shared sidebar filters and return the selected source window without changing canonical records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

import pandas as pd
import streamlit as st

from laclaugpt_visualization.data import filter_frame


def _list_values(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame:
        return []
    values: set[str] = set()
    for value in frame[column]:
        if isinstance(value, (list, tuple, set)):
            values.update(str(item) for item in value if item not in (None, ""))
        elif value not in (None, ""):
            values.add(str(value))
    return sorted(values)


def apply_ai26_filters(
    frame: pd.DataFrame,
    selections: Mapping[str, Iterable[str]],
    query: str = "",
) -> pd.DataFrame:
    """Apply ordinary text and metadata filters, preserving multi-label records."""
    return filter_frame(
        frame,
        query=query,
        platforms=list(selections.get("platforms", ())),
        countries=list(selections.get("countries", ())),
        languages=list(selections.get("languages", ())),
        formations=list(selections.get("formations", ())),
        authors=list(selections.get("authors", ())),
        topics=list(selections.get("topics", ())),
    )


def _sidebar(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    from laclaugpt_visualization.ai26_networks import (
        coded_labels,
        filter_coded_records,
        filter_publication_window,
        period_bounds,
    )

    st.sidebar.markdown("### AI26 filters")
    query = st.sidebar.text_input("Search text")
    selections = {
        "platforms": st.sidebar.multiselect(
            "Source/platform", _list_values(frame, "source_platform")
        ),
        "languages": st.sidebar.multiselect("Language", _list_values(frame, "source_language")),
        "countries": st.sidebar.multiselect(
            "Country/region", _list_values(frame, "source_country")
        ),
        "formations": st.sidebar.multiselect("Formation", _list_values(frame, "formations")),
        "authors": st.sidebar.multiselect(
            "Username / account", _list_values(frame, "source_author")
        ),
        "topics": st.sidebar.multiselect("Topic / concept", _list_values(frame, "topics")),
    }
    actors = sorted(
        {label for row in frame.to_dict("records") for label in coded_labels(row, "entities")}
    )
    empties = sorted(
        {
            label
            for row in frame.to_dict("records")
            for label in coded_labels(row, "empty_signifier_candidates")
        }
    )
    selections["actors"] = st.sidebar.multiselect("Coded actor", actors)
    selections["empty_signifiers"] = st.sidebar.multiselect("Empty-signifier candidate", empties)
    preset = st.sidebar.selectbox(
        "Publication period (UTC)",
        (
            "All loaded dates",
            "Last 24 hours",
            "Last 7 days",
            "Selected UTC day",
            "Selected UTC week",
            "Custom UTC dates",
        ),
    )
    day = last = None
    if preset in {"Selected UTC day", "Selected UTC week", "Custom UTC dates"}:
        day = st.sidebar.date_input(
            "Any day in week" if preset == "Selected UTC week" else "Start / selected day",
        )
    if preset == "Custom UTC dates":
        last = st.sidebar.date_input("End date (inclusive)")
    filtered = apply_ai26_filters(frame, selections, query=query)
    filtered = filter_coded_records(
        filtered,
        actors=tuple(selections["actors"]),
        empty_signifiers=tuple(selections["empty_signifiers"]),
    )
    try:
        start, end = period_bounds(preset, selected_start=day, selected_end=last)
        filtered = filter_publication_window(filtered, start, end)
        selections["publication_start"] = start.isoformat() if start is not None else None
        selections["publication_end_exclusive"] = end.isoformat() if end is not None else None
    except ValueError as exc:
        st.sidebar.warning(str(exc))
        filtered = filtered.iloc[0:0]
    st.sidebar.caption(
        "Publication clock only. Missing publication dates are excluded from dated views."
    )
    st.sidebar.caption(f"Active view: {len(filtered):,} / {len(frame):,} loaded records")
    return filtered, selections
