"""AI26 multimethod Explore page in the unified Streamlit workbench."""

from pathlib import Path

import streamlit as st

from laclaugpt_visualization.app import _load_default_frame
from laclaugpt_visualization.config import get_settings
from laclaugpt_visualization.demo_auth import require_login
from laclaugpt_visualization.demo_guard import require_research_surface
from laclaugpt_visualization.multimethod_page import render_ai26_multimethod_workspace

# Issue #342: a public demo copy must not serve a research workbench page.
require_research_surface()

st.set_page_config(page_title="AI26 multi-method Explore", layout="wide")
# Security gate (#263): the multipage nav reaches every script directly, so each page gates itself before it
# reads anything. A session that authenticated on the main page stays authenticated here.
require_login()
st.title("LaclauGPT Data Visualization")
settings = get_settings()
settings.ensure_local_directories()
frame = _load_default_frame()
if frame is None:
    import pandas as pd

    frame = pd.DataFrame()
roots = [Path(settings.data_dir)]
if settings.analysis_data_dir is not None:
    roots.insert(0, Path(settings.analysis_data_dir))
render_ai26_multimethod_workspace(frame, roots)
