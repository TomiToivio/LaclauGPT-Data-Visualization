"""Read-only private administration workspace over the existing bounded snapshot."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pandas as pd


def _names(value: Any) -> set[str]:
    if isinstance(value, str):
        return {value.strip().casefold()}
    if isinstance(value, Mapping):
        names = set()
        for key in ("name", "label", "canonical_name", "aliases"):
            names.update(_names(value.get(key)))
        return names
    if isinstance(value, (list, tuple)):
        return set().union(*(_names(item) for item in value))
    return set()


def entity_matches(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Exact case-insensitive lookup, not an entity resolution or identity inference."""
    needle = name.strip().casefold()
    if not needle:
        return frame.iloc[:0]
    columns = [key for key in ("entities", "source_author", "signifiers") if key in frame]
    mask = [
        any(needle in _names(row[key]) for key in columns)
        for row in frame[columns].to_dict("records")
    ] if columns else [False] * len(frame)
    return frame.loc[mask]


def render_admin_workspace(st, snapshot, frame: pd.DataFrame) -> None:
    """Caller must enforce the existing private profile and login before invoking."""
    st.subheader("Research administration")
    st.caption("AI26 only · bounded loaded window · read-only inspection")
    st.write(dict(snapshot.counts))
    st.caption("Use Configuration for existing setting proposals, Networks for evidence-linked "
               "graphs, Records for source inspection, and RAG Chat for upstream retrieval.")
    name = st.text_input("Exact entity, author or signifier name", key="admin_entity_name")
    if name.strip():
        matches = entity_matches(frame, name)
        st.caption(f"{len(matches)} matching rows in the filtered window; not a corpus-wide count.")
        cols = [key for key in ("source_url", "source_author", "entities", "signifiers")
                if key in matches]
        st.dataframe(matches[cols], hide_index=True)
    st.markdown("#### Loaded dataframe")
    columns = st.multiselect("Columns", list(frame.columns),
                             default=[key for key in ("source_url", "analysis_status")
                                      if key in frame], key="admin_frame_columns")
    size = st.selectbox("Rows per page", [25, 50, 100], key="admin_frame_size")
    pages = max(1, (len(frame) + size - 1) // size)
    page = st.number_input("Page", min_value=1, max_value=pages, value=1,
                           key="admin_frame_page")
    if columns:
        start = (int(page) - 1) * size
        st.dataframe(frame.iloc[start:start + size][columns], hide_index=True)
    st.info("Wiki editing, canonical aliases/translations, layered codebook editing and "
            "direct graph database queries require approved upstream service contracts. "
            "No duplicate knowledge store is created here.")
