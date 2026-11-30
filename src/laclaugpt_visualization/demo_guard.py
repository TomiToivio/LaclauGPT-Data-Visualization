"""Refuse the research workbench pages inside a public demo copy (issue #342).

The multipage scripts under ``pages/`` are researcher tools: they open local artifacts, import
configuration snapshots and write review state. A public copy must not serve any of them, and
hiding the navigation is not enough — a page is reachable by URL whether or not a link to it is
rendered. Each page therefore calls ``require_research_surface()`` before it reads anything.
"""

from __future__ import annotations

import streamlit as st

from laclaugpt_visualization.config import get_settings

_DEMO_REFUSAL = (
    "This page belongs to the private research workbench and is not part of the public AI26 demo."
)


def require_research_surface() -> None:
    """Stop the page when this process runs as a public demo copy."""
    if get_settings().demo_mode:
        st.error(_DEMO_REFUSAL)
        st.stop()
