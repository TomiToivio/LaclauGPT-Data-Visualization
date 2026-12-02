"""Show bounded private operational summaries and offer derived-cache cleanup."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.integrations.hermes import (
    clear_derived_cache,
    inspect_effective_config,
)


def _hermes(settings: Settings, frame: pd.DataFrame) -> None:
    st.caption(
        "Hermes is bounded to Visualization-owned diagnostics, summaries, review requests and "
        "explicit coordination actions. No shell access is exposed here."
    )
    st.json(inspect_effective_config(settings))
    st.json({"records_in_filtered_view": len(frame), "columns": sorted(frame.columns)[:100]})
    if st.button("Clear local derived cache"):
        st.json(clear_derived_cache(settings))
