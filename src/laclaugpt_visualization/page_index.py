"""Where each dashboard page actually lives (#410).

The repository has more than one Streamlit entry point, and a researcher arriving at the repository needs
one answer, not an archaeology exercise: *which file do I open to change this page?*

This module is that answer, in one place, and it is the only place. The README table is generated from it
by `tools/pages_map.py`, and `tests/test_issue_410_pages_map.py` fails when either side drifts — a page
named here that no longer exists, a page function that moved, or a README that was edited by hand.

Adding a page is therefore two edits: an entry here, and `python tools/pages_map.py --write`.
"""

from __future__ import annotations

from dataclasses import dataclass

PACKAGE = "src/laclaugpt_visualization"

#: README markers the generated table lives between.
START_MARKER = "<!-- pages-map:start -->"
END_MARKER = "<!-- pages-map:end -->"


@dataclass(frozen=True)
class Page:
    """One dashboard surface and the file a reader should open to change it."""

    label: str
    file: str
    entry: str
    purpose: str


#: The unified workbench (`laclaugpt-visualize`) — one Streamlit app, tabs rendered by `app.py`.
WORKBENCH: tuple[Page, ...] = (
    Page(
        "Monitor",
        f"{PACKAGE}/app.py",
        "_monitor_page",
        "collection and analysis counts for the current view",
    ),
    Page(
        "Researcher Review",
        f"{PACKAGE}/app.py",
        "_review_page",
        "one record read in full: summary, evidence, provenance, speech panel",
    ),
    Page(
        "Explore",
        f"{PACKAGE}/app.py",
        "_explore_page",
        "label distributions and per-source drill-down",
    ),
    Page(
        "Graph Explorer",
        f"{PACKAGE}/app.py",
        "_graph_explorer_page",
        "actor/concept networks; layout and rendering live in `graph_explorer.py`",
    ),
    Page(
        "Timeline & Map",
        f"{PACKAGE}/app.py",
        "_timeline_map_page",
        "publication over time and geography",
    ),
    Page(
        "Reports",
        f"{PACKAGE}/app.py",
        "_reports_page",
        "human-readable summaries and downloadable reports",
    ),
    Page(
        "Research Data",
        f"{PACKAGE}/app.py",
        "_research_data_page",
        "the analysis products behind the charts, as tables",
    ),
    Page(
        "Live Status",
        f"{PACKAGE}/app.py",
        "_live_status_page",
        "worker, queue and freshness status",
    ),
    Page(
        "Plugin Library",
        f"{PACKAGE}/app.py",
        "_plugin_library_page",
        "optional plugin-rendered tabs; plugin definitions live in `plugins.py`",
    ),
    Page(
        "EP24 Improved",
        f"{PACKAGE}/app.py",
        "_ep24_improved_page",
        "the historical EP24 view; only mounted when the project is EP24",
    ),
)

#: Active AI26 dashboard pages. These are implementations, not separate launch scripts.
AI26_PAGES: tuple[Page, ...] = (
    Page("Monitor", f"{PACKAGE}/ai26_monitor_page.py", "_monitor", "storage counts and loaded-window activity"),
    Page("Explore", f"{PACKAGE}/ai26_explore_page.py", "_explore", "timelines, distributions and label overlap"),
    Page("Networks", f"{PACKAGE}/ai26_network_page.py", "_networks", "source-linked graph preview and private export"),
    Page("Records", f"{PACKAGE}/ai26_records_page.py", "_records", "source evidence and record inspection"),
    Page("Reports", f"{PACKAGE}/ai26_reports_page.py", "_reports", "existing local reports and evidence links"),
    Page("RAG Chat", f"{PACKAGE}/ai26_rag_page.py", "_rag", "existing retrieval interface"),
    Page("Configuration", f"{PACKAGE}/ai26_configuration_page.py", "_configuration", "visualization settings"),
    Page("Hermes", f"{PACKAGE}/ai26_hermes_page.py", "_hermes", "existing research handoff"),
    Page("Diagnostics", f"{PACKAGE}/ai26_diagnostics_page.py", "_diagnostics", "snapshot and service diagnostics"),
    Page("Cyborg Theorist", f"{PACKAGE}/research_assistant_ui.py", "render_research_assistant", "optional authorized researcher interface"),
)

#: Separate Streamlit entry points, each started on its own.
STANDALONE: tuple[Page, ...] = (
    Page(
        "AI26 dashboard",
        f"{PACKAGE}/ai26_dashboard.py",
        "run",
        "the Laskin AI26 dashboard (public demo and private admin profiles); "
        "its data helpers are the `ai26_*.py` modules beside it",
    ),
    # Streamlit scripts: started with `streamlit run`, so there is no entry function to name.
    Page("Live steps", f"{PACKAGE}/live_steps_app.py", "", "the live step-by-step operations view"),
    Page(
        "EP24 reprocessed",
        f"{PACKAGE}/ep24_reprocessed_app.py",
        "",
        "the EP24 reprocessing view; logic in `ep24_reprocessed.py`",
    ),
    Page(
        "Multimethod Explore",
        f"{PACKAGE}/pages/1_AI26_Multimethod_Explore.py",
        "",
        "Streamlit multipage: AI26 exploration",
    ),
    Page("DNA", f"{PACKAGE}/pages/2_DNA.py", "", "Streamlit multipage: discourse network analysis"),
    Page("SNA", f"{PACKAGE}/pages/3_SNA.py", "", "Streamlit multipage: social network analysis"),
    Page(
        "Control Plane",
        f"{PACKAGE}/pages/Control_Plane.py",
        "",
        "Streamlit multipage: local snapshots and operations",
    ),
    Page(
        "Graph + Context Explorer",
        f"{PACKAGE}/pages/Graph_Context_Explorer.py",
        "",
        "Streamlit multipage: graph and retrieval context side by side",
    ),
    Page(
        "RDF explorer",
        f"{PACKAGE}/pages/rdf_explorer.py",
        "",
        "Streamlit multipage: the RDF knowledge graph",
    ),
    Page(
        "Knowledge Base",
        f"{PACKAGE}/pages/Knowledge_Base.py",
        "",
        "Streamlit multipage: researcher guide, change ledger and sync state (#330)",
    ),
)


#: A folder map, short enough that a newcomer reads it and true enough to be tested.
DIRECTORY_GUIDE: tuple[tuple[str, str], ...] = (
    (
        f"{PACKAGE}/",
        (
            "The application: `app.py` mounts the tabs, `ai26_dashboard.py` is the Laskin dashboard, "
            "and one module per concern (data access, filtering, charts, export)"
        ),
    ),
    (f"{PACKAGE}/pages/", "Streamlit multipage entry points, each started by Streamlit itself"),
    (f"{PACKAGE}/ai26_graph_assets/", "Static assets the AI26 graph views embed"),
    ("scripts/", "Deployment, release and verification scripts (not imported by the app)"),
    ("tests/", "Regression and contract tests, including the isolation guards"),
    ("docs/", "Researcher-facing notes: methods, acceptance records, operational guides"),
    ("tools/", "Repository maintenance commands, e.g. `pages_map.py`"),
)


def all_pages() -> tuple[Page, ...]:
    return AI26_PAGES + WORKBENCH + STANDALONE


def render_markdown() -> str:
    """The README block: a table a newcomer can follow without opening a single file first."""
    lines = [
        START_MARKER,
        "",
        "### Active AI26 dashboard — [ai26_dashboard.py](src/laclaugpt_visualization/ai26_dashboard.py)",
        "",
        "| Tab | Main file | What it shows |",
        "| --- | --- | --- |",
    ]
    lines += [
        f"| {page.label} | [`{page.file.split('/')[-1]}`]({page.file}) → `{page.entry}` | {page.purpose} |"
        for page in AI26_PAGES
    ]
    lines += [
        "",
        "The public demo mounts only Explore, Networks and Records. See the [researcher walkthrough](docs/AI26_RESEARCHER_WALKTHROUGH.md).",
        "",
        "### The unified workbench — `laclaugpt-visualize` → `app.py`",
        "",
        "| Tab | Main file | What it shows |",
        "| --- | --- | --- |",
    ]
    lines += [
        f"| {page.label} | [`{page.file}`]({page.file}) → `{page.entry}` | {page.purpose} |" for page in WORKBENCH
    ]
    lines += [
        "",
        "### Separate entry points",
        "",
        "| App | Main file | What it shows |",
        "| --- | --- | --- |",
    ]
    for page in STANDALONE:
        entry = f" → `{page.entry}`" if page.entry else ""
        lines.append(f"| {page.label} | [`{page.file}`]({page.file}){entry} | {page.purpose} |")
    lines += [
        "",
        "### Where things are",
        "",
        "| Directory | What lives there |",
        "| --- | --- |",
    ]
    lines += [f"| [`{path}`]({path}) | {purpose} |" for path, purpose in DIRECTORY_GUIDE]
    lines += [
        "",
        (
            "Shared code stays out of the pages: data access in `data.py` and `canonical.py`, filtering "
            "in `filter_frame`, configuration in `config.py`, deployment in `admin_profile.py` and the "
            "`scripts/` directory, and historical EP24 compatibility in the `ep24_*.py` modules."
        ),
        "",
        END_MARKER,
    ]
    return "\n".join(lines)
