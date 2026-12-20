"""AI26 distributed researcher dashboard.

MongoDB is the durable source of research state. Redis is coordination only. This module
composes the existing Visualization contracts into a bounded private AI26 research workbench
and never downloads multimodal blobs merely for display.
"""

from __future__ import annotations

import json
import os
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from laclaugpt_visualization import demo_about, demo_provenance
from laclaugpt_visualization.admin_profile import (
    AdminProfileError,
    is_admin_mode,
    validate_admin_profile,
)
from laclaugpt_visualization.admin_profile import (
    describe as describe_admin_profile,
)
from laclaugpt_visualization.ai26_configuration_page import _configuration
from laclaugpt_visualization.ai26_control import (
    MUTABLE_VISUALIZATION_SETTINGS,  # noqa: F401 -- compatibility import
    RedisAI26ControlPlane,  # noqa: F401 -- compatibility import
    ai26_redis_contract,  # noqa: F401 -- compatibility import
)
from laclaugpt_visualization.ai26_database import (
    AI26_PROJECT_ID,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    VALID_TAGS,
    LiveSnapshot,  # noqa: F401 -- compatibility import
    _as_utc_timestamp,  # noqa: F401 -- compatibility import
    _merge_record,  # noqa: F401 -- compatibility import
    _mongo_client,  # noqa: F401 -- compatibility import
    ai26_collection_names,  # noqa: F401 -- compatibility import
    ai26_namespace,
    load_ai26_snapshot,
)
from laclaugpt_visualization.ai26_diagnostics_page import _diagnostics
from laclaugpt_visualization.ai26_explore_page import _explore
from laclaugpt_visualization.ai26_filters import (
    _sidebar,
    apply_ai26_filters,  # noqa: F401 -- compatibility import
)
from laclaugpt_visualization.ai26_hermes_page import _hermes
from laclaugpt_visualization.ai26_monitor_page import _monitor
from laclaugpt_visualization.ai26_network_page import _networks
from laclaugpt_visualization.ai26_rag_page import _rag
from laclaugpt_visualization.ai26_records_page import _records
from laclaugpt_visualization.ai26_reports_page import _reports
from laclaugpt_visualization.ai26_research_ux import render_header
from laclaugpt_visualization.ai26_trends import (
    TrendReportError,
    load_trend_report,
)
from laclaugpt_visualization.ai26_trends import (
    headline as trend_headline,
)
from laclaugpt_visualization.ai26_trends import (
    provenance_line as trend_provenance,
)
from laclaugpt_visualization.ai26_trends import (
    table_rows as trend_rows,
)
from laclaugpt_visualization.config import Settings, get_settings
from laclaugpt_visualization.data import load_frame
from laclaugpt_visualization.demo_auth import auth_config_path, configured_password, require_login

#: Views a public copy may render (issue #342). Everything else reads a private service, writes
#: review state, or exposes host configuration, so a demo copy does not build those tabs at all.
DEMO_TABS = ("Explore", "Networks", "Records")

#: Columns a public demo may render. The demo reads the same store as the research deployment, so
#: the surface is narrowed by projection rather than by trusting each view to be careful: review
#: state, provenance events, raw-capture references, internal identifiers and diagnostic fields
#: are dropped before any view sees the frame (issue #342 owner decision).
PUBLIC_FIELDS = (
    "source_url",
    "content_title",
    "source_author",
    "source_platform",
    "source_timestamp",
    "source_language",
    "source_country",
    "arena",
    "source_text",
    "caption",
    "summary",
    "human_readable_summary",
    "translated_text",
    "transcript",
    "ocr",
    "formations",
    "signifiers",
    "nodal_points",
    "topics",
    "entities",
    "imaginaries",
    "discourses",
    "us",
    "them",
    "frontier",
    "affects",
    "uncertainties",
    "analysis_status",
)


def public_demo_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Project a frame onto the public demo allowlist.

    Everything absent from ``PUBLIC_FIELDS`` is private by default: a field added to the research
    frame later stays invisible to a visitor until someone deliberately publishes it. Views guard
    on ``field in frame``, so a dropped column removes its widget instead of rendering an empty one.
    """
    keep = [field for field in PUBLIC_FIELDS if field in frame]
    def eligible(row):
        arena = row.get("arena")
        labels = arena.split(" + ") if isinstance(arena, str) else []
        return (
            row.get("role") == "public"
            and row.get("public_identity") == "public_role_only"
            and bool(labels)
            and all(label in {"elite", "elites", "grassroots", "parliamentary"} for label in labels)
            and (row.get("relevance") == "relevant" or
                 ("grassroots" not in labels and pd.isna(row.get("relevance"))))
        )

    mask = [eligible(row) for row in frame.to_dict("records")]
    return frame.loc[mask, keep].copy()
CAVEAT = (
    "Visualization is descriptive. Frequency, centrality, clustering, semantic proximity and "
    "layout position do not by themselves establish hegemony, nodal status, equivalence, "
    "ideological formation or antagonistic frontier. Inspect evidence, uncertainty and review state."
)


def _readable_text(value: Any, fallback: str = "Not available") -> str:
    """Keep missing pandas values and nested text from breaking close reading."""
    if value is None or value is pd.NA:
        return fallback
    if isinstance(value, str):
        return value.strip() or fallback
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False, default=str)
    try:
        if bool(pd.isna(value)):
            return fallback
    except (ValueError, TypeError):
        pass
    return str(value)


def _ranked_bar(table: pd.DataFrame, label_column: str, title: str):
    """Horizontal bars ordered so the most frequent item is prominent."""
    subset = table.head(15).copy()
    subset[label_column] = subset[label_column].astype(str)
    subset = subset.iloc[::-1]
    figure = px.bar(
        subset,
        x="count",
        y=label_column,
        orientation="h",
        title=title,
        labels={"count": "Records", label_column: "Label"},
        text="count",
    )
    figure.update_layout(
        height=max(280, min(620, 115 + len(subset) * 30)),
        margin={"l": 12, "r": 20, "t": 48, "b": 28},
        yaxis_title=None,
        showlegend=False,
    )
    figure.update_traces(textposition="outside", cliponaxis=False)
    return figure


def run_demo(settings: Settings) -> None:
    """Render the public demonstration copy (issue #342).

    Two approved sources, chosen explicitly by the operator:

    - ``demo_source=live``: held pending separate security approval (#366).
    - ``demo_source=bundle`` (default): a versioned export written by
      ``scripts/export_ai26_demo_bundle.py``, for an offline or scheduled snapshot.

    Neither path builds the Reports, RAG Chat, Configuration, Hermes or Diagnostics tabs: those
    read a service, write review state, or expose host configuration. Neither path writes to the
    store, and neither falls back to the other when its source is missing.
    """
    st.set_page_config(page_title="LaclauGPT AI26 Public Demo", layout="wide")
    render_header()
    st.caption("Public demonstration of non-official AI26 research · read-only")
    st.markdown(demo_about.PROJECT_LINKS, unsafe_allow_html=False)
    st.warning(CAVEAT)
    if settings.project_id.casefold() != AI26_PROJECT_ID:
        # Issue #342: EP24 is an official university project and is permanently out of scope for
        # this demo. Refusing the project here — before any read — keeps that a property of the
        # code rather than a promise in a document.
        st.error("This public demo serves AI26 only; EP24 is out of scope and was not read.")
        return
    if settings.demo_source == "live":
        st.error("Public live database access is disabled pending separate security approval.")
        return
    frame = _demo_frame(settings)
    if frame is None or frame.empty:
        st.error("No demo bundle loaded. Set LACLAUGPT_VIS_DEMO_BUNDLE to the approved bundle.")
        return
    bundle_file = demo_provenance.records_file(
        settings.demo_bundle, settings.data_dir / "demo"
    )
    provenance = demo_provenance.read_bundle_provenance(bundle_file)
    for message in demo_provenance.provenance_warnings(
        provenance, loaded=len(frame), declared_as_of=settings.demo_as_of
    ):
        st.warning(message)
    st.info(
        f"Demo data: {demo_provenance.provenance_line(provenance, loaded=len(frame))} · "
        "DNA and SNA are experimental Phase 2 products"
    )
    demo_about.render_demo_about(st, provenance)
    frame = public_demo_frame(frame)
    frame.attrs["public_demo"] = True
    filtered, _filters = _sidebar(frame)
    filtered.attrs["public_demo"] = True
    st.sidebar.caption("Public demo · read-only · no writes, no review changes")
    explore_tab, networks_tab, records_tab = st.tabs(list(DEMO_TABS))
    with explore_tab:
        _explore(filtered)
    with networks_tab:
        _networks(filtered, None, artifact_path=None, public_demo=True)
    with records_tab:
        _records(filtered)


def _demo_frame(settings: Settings) -> pd.DataFrame | None:
    """The approved demo bundle, or ``None`` when it is missing.

    The configured path may be the bundle itself or the directory that holds it: the sanitized
    environment example names the release directory (``.../current``), the systemd unit names the
    file inside it (``.../current/records.jsonl``), and an operator should not have to know which
    one this function wants. A directory that does not contain ``records.jsonl`` is still a
    missing bundle, never a reason to read somewhere else.
    """
    bundle = demo_provenance.records_file(settings.demo_bundle, settings.data_dir / "demo")
    if not bundle.is_file():
        return None
    try:
        return load_frame(bundle, settings)
    except (OSError, ValueError):
        return None


TRENDS_JSON_ENV = "LACLAUGPT_VIS_TRENDS_JSON"


def _render_trends_section() -> None:
    """Render Analysis's published trend payload, if this admin copy was pointed at one (#384).

    The verdict leads and the numbers follow; an unreadable or unknown payload is reported as
    unavailable rather than approximated. Nothing here queries a store or calls a model.
    """
    path = (os.environ.get(TRENDS_JSON_ENV) or "").strip()
    if not path:
        return
    st.subheader("Daily discourse trends")
    try:
        report = load_trend_report(path)
    except TrendReportError as exc:
        st.warning(f"Trend payload not shown: {exc}")
        return
    st.caption(trend_headline(report))
    st.caption(trend_provenance(report))
    for warning in report.warnings:
        st.caption(f"· {warning}")
    rows = trend_rows(report)
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.caption("No label rows were published for this window.")


def run() -> None:
    """Validate the profile, load one snapshot, filter it and render the permitted pages."""
    settings = get_settings()
    admin_profile = None
    if is_admin_mode():
        # Issue #385: the private admin profile is loopback-only, authenticated, and never the
        # public demo. Every check runs before a page is rendered or a corpus is read.
        try:
            admin_profile = validate_admin_profile(
                host=settings.server_host,
                port=settings.server_port,
                demo_mode=settings.demo_mode,
                password_configured=bool(configured_password()),
                auth_config_configured=auth_config_path() is not None,
            )
        except AdminProfileError as exc:
            st.set_page_config(page_title="LaclauGPT AI26 Admin", layout="wide")
            st.error(str(exc))
            st.stop()
    if settings.demo_mode:
        # Issue #342: a copied public demo renders the approved bundle and nothing else. The
        # research deployment below is untouched because demo mode defaults to off.
        return run_demo(settings)
    st.set_page_config(page_title="LaclauGPT AI26 Research Dashboard", layout="wide")
    if admin_profile is not None and not require_login():
        return
    render_header()
    if admin_profile is not None:
        st.caption(describe_admin_profile(admin_profile))
        _render_trends_section()
    st.caption("Live AI26 research dashboard · descriptive observations and source evidence")
    st.warning(CAVEAT)
    ai26_namespace(settings)
    if settings.storage != "distributed" or settings.data_backend != "mongodb":
        st.error("AI26 live dashboard requires distributed storage with MongoDB durable data.")
        return
    page_size = st.sidebar.number_input(
        "Loaded live window",
        min_value=100,
        max_value=MAX_PAGE_SIZE,
        value=DEFAULT_PAGE_SIZE,
        step=100,
    )
    st.sidebar.caption(
        "Live data is read when the page reruns. Use Refresh now to request "
        "a new snapshot; automatic background polling is not enabled."
    )
    if st.sidebar.button("Refresh now"):
        st.cache_data.clear()
    # #324: one tag at a time. "All" is the project view, which is what the dashboard showed before tags
    # existed; a selected tag narrows both the records and the counts beside them.
    tag_choice = st.sidebar.selectbox("Tag", ("All", *VALID_TAGS), index=0)
    selected_tag = None if tag_choice == "All" else tag_choice
    try:
        snapshot = load_ai26_snapshot(settings, limit=int(page_size), tag=selected_tag)
    except (OSError, RuntimeError, ValueError, TimeoutError) as exc:
        st.error(
            "The AI26 live data source is unavailable. Check the private MongoDB "
            "connection, dashboard credentials and service logs."
        )
        st.caption(f"Error category: {type(exc).__name__}. No research records were loaded.")
        return
    filtered, filters = _sidebar(snapshot.frame)
    st.sidebar.caption(f"Last loaded: {snapshot.loaded_at} · manual refresh")
    tab_names = [
        "Monitor",
        "Explore",
        "Networks",
        "Records",
        "Reports",
        "RAG Chat",
        "Configuration",
        "Hermes",
        "Diagnostics",
    ]
    # Issue #384/#385: a private surface is decided by policy, not by a bare environment lookup — the
    # renderer independently requires an authenticated researcher, and surface_policy refuses every
    # private surface outright when this process is the public demo.
    from laclaugpt_visualization import surface_policy

    surfaces = surface_policy.resolve_surfaces(
        demo_mode=settings.demo_mode, admin_profile_validated=admin_profile is not None
    )
    research_chat_allowed = surfaces.allows("research_chat")
    if research_chat_allowed:
        tab_names.append("Cyborg Theorist")
    admin_allowed = surfaces.allows("admin_controls")
    if admin_allowed:
        tab_names.append("Admin")
    if surfaces.refused:
        st.sidebar.caption(surface_policy.describe(surfaces))
    tabs = st.tabs(tab_names)
    (
        monitor_tab, explore_tab, networks_tab, records_tab, reports_tab,
        rag_tab, configuration_tab, hermes_tab, diagnostics_tab, *optional_tabs,
    ) = tabs
    with monitor_tab:
        _monitor(snapshot, filtered)
    with explore_tab:
        _explore(filtered)
    with networks_tab:
        _networks(filtered, settings)
    with records_tab:
        _records(filtered)
    with reports_tab:
        _reports(settings, filtered)
    with rag_tab:
        _rag(settings, filters)
    with configuration_tab:
        _configuration(settings)
    with hermes_tab:
        _hermes(settings, filtered)
    with diagnostics_tab:
        _diagnostics(settings, snapshot, filtered)
    if research_chat_allowed:
        from laclaugpt_visualization.research_assistant_ui import render_research_assistant

        with optional_tabs[0]:
            render_research_assistant(st, settings, filters)
    if admin_allowed:
        from laclaugpt_visualization.admin_workspace import render_admin_workspace

        with optional_tabs[-1]:
            render_admin_workspace(st, snapshot, filtered)


if __name__ == "__main__":
    run()
