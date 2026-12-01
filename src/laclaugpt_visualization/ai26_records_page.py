"""Display the researcher-readable record table and source inspector."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from laclaugpt_visualization.ai26_research_ux import render_record_picker, researcher_table


def _records(frame: pd.DataFrame) -> None:
    """Show the allowed human-readable fields and let the researcher inspect one source."""
    if frame.empty:
        st.info("No records match the current filters.")
        return
    table = researcher_table(frame)
    if len(table.columns):
        st.dataframe(table, width="stretch", hide_index=True)
    render_record_picker(frame, "ai26_records_inspector")
