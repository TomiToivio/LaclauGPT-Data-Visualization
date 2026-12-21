# LaclauGPT Data Visualization

[Project website](https://tomitoivio.github.io/LaclauGPT/) · [Research and citation](https://tomitoivio.github.io/LaclauGPT/research/) · [Read-only demo](https://laclaugpt.site/)

**Other repositories** · [LaclauGPT](https://github.com/TomiToivio/LaclauGPT#readme) · [Data Collection](https://github.com/TomiToivio/LaclauGPT-Data-Collection#readme) · [Data Analysis](https://github.com/TomiToivio/LaclauGPT-Data-Analysis#readme)

Compare provisional annotations with the available evidence and consider alternative readings. Researchers make the final interpretation. The public demo supports exploration only. Review changes and settings belong in an authorised workspace.

[Published short-video study](https://hrcak.srce.hr/352155) · [AI contestation draft](https://github.com/TomiToivio/LaclauGPT/blob/main/LaclauGPT_Ideological_Contestation_Over_AI.md) · [HEPP slides, 21 December 2026 (PPTX)](https://github.com/TomiToivio/LaclauGPT/raw/refs/heads/main/docs/assets/HEPP-2026-12-21-LaclauGPT.pptx)

[![tests](https://github.com/TomiToivio/LaclauGPT-Data-Visualization/actions/workflows/tests.yml/badge.svg)](https://github.com/TomiToivio/LaclauGPT-Data-Visualization/actions/workflows/tests.yml)

[![DOI](https://zenodo.org/badge/github/1371783398.svg)](https://doi.org/10.5281/zenodo.24715116)

[![Read the paper](https://img.shields.io/badge/Publication-Read%20the%20paper-blue)](https://hrcak.srce.hr/352155)

## Software citation and archival

LaclauGPT releases are archived in Zenodo.

- Software DOI: https://doi.org/10.5281/zenodo.24715116
- Citation metadata: [CITATION.cff](CITATION.cff)

Explore and review canonical research results using dashboards, charts and network views. Visualization does not collect sources or generate new scientific classifications.

<!-- shared-description:start -->
**LaclauGPT** is the research hub of **Discourse Machine** — the Anarcho-Computational/Discourse-Theoretical
Machine (AC/DT) — an open-source pipeline for collecting, analysing and visualising research data.
[Tomi Toivio](https://orcid.org/0000-0002-1335-0478) created it in
[HEPP at the University of Helsinki](https://www.helsinki.fi/en/conferences/emotions-populism-and-polarised-politics-media-and-culture)
for the 2024 European Parliament election study (EP24). It brings social science and social data science
together through multimodality, Laclau and Mouffe's discourse theory, and large language models.

Credit the collective research design separately from software authorship. [Palonen et al.](https://doi.org/10.20901/an.23.06)
describe AC/DT as an interpretive practice. Drawing on Feyerabend, researchers choose and revise methods as the
material and research question demand. In EP24, researchers observed what curated feeds showed during a
common collection period, kept field notes and used computational annotation to revisit the videos. A feed
observation, an LLM annotation and a researcher's interpretation each have a different evidential status.
Preserve those distinctions when documenting how a political claim was inferred from speech, images or sound.
The paper credits researchers from [CO3](https://www.co3socialcontract.eu/), [PLEDGE](https://www.pledgeproject.eu/),
[MORES](https://mores-horizon.eu/about) and [ENDURE](https://www.endure-project.org/project/index.html). See
[Palonen et al., pp. 168–171](https://hrcak.srce.hr/file/508014) and the
[Helka record](https://helka.helsinki.fi/permalink/358UOH_INST/1ict7no/cdi_crossref_primary_10_20901_an_23_06).
<!-- shared-description:end -->

## Research projects

| Project | Status | Focus |
| --- | --- | --- |
| AI26 | Active | Ideological contestation over AI; longitudinal research |
| FI27 | Planned / disabled | Finnish parliamentary election discourse |
| EP24 | Historical | European Parliament elections; multimodal methodological case |

One generic pipeline is the approved direction: projects are versioned configurations and research views, not software forks. Multi-project support is being introduced incrementally; AI26 remains the active runtime. FI27 is not yet activated and restricted EP24 data remain separate. [Multi-project architecture](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/architecture/MULTI_PROJECT_RESEARCH.md).
## The pipeline

| Repository | Responsibility |
| --- | --- |
| [LaclauGPT](https://github.com/TomiToivio/LaclauGPT) | Research hub, theory, manuscript and shared contracts |
| [Data Collection](https://github.com/TomiToivio/LaclauGPT-Data-Collection) | Acquire and normalize source material and provenance |
| [Data Analysis](https://github.com/TomiToivio/LaclauGPT-Data-Analysis) | Evidence-linked LLM-assisted discourse analysis |
| [Data Visualization](https://github.com/TomiToivio/LaclauGPT-Data-Visualization) | Explore, visualize and review analytical results |

`Collection → Analysis → Visualization` · Shared [canonical data contract](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/CANONICAL_DATA_CONTRACT.md).

## Research and methodology

- [Four manuscripts](https://github.com/TomiToivio/LaclauGPT/blob/main/MANUSCRIPTS.md) — separate unpublished publications, written and edited only by Tomi Toivio; only the AI26 project plan has a dated deadline.
- [AI26 arena labels and publication boundary](docs/AI26_ARENA_LABELS.md) — displays the shared arena vocabulary; never assigns one.
- [Theory and methodology](https://github.com/TomiToivio/LaclauGPT/blob/main/THEORY.md) — Ernesto Laclau and Chantal Mouffe, supported by computational social science.
- [Roadmap](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/ROADMAP.md).

Software evolves continuously on `main`; historical phase labels are archival, not milestones. Model outputs are provisional evidence-linked interpretations for human review, not autonomous scientific conclusions. Keep research data, credentials and private operational configuration outside public Git.

## Citation

Palonen, M. E. E., Alekseev, A., Toivio, T., Koljonen, J., Carrilho, K., & Agarwal, V. (2026). Studying the 2024 European Elections through Short Videos: An AC/DT Approach. *Anali Hrvatskog politološkog društva*, 23(1). [https://doi.org/10.20901/an.23.06](https://doi.org/10.20901/an.23.06).

See [CITATION.cff](CITATION.cff) for machine-readable citation metadata and software version. The published article is distinct from the current unpublished manuscript.

## Unified application

<!-- pages-map:start -->

### Active AI26 dashboard — [ai26_dashboard.py](src/laclaugpt_visualization/ai26_dashboard.py)

| Tab | Main file | What it shows |
| --- | --- | --- |
| Monitor | [`ai26_monitor_page.py`](src/laclaugpt_visualization/ai26_monitor_page.py) → `_monitor` | storage counts and loaded-window activity |
| Explore | [`ai26_explore_page.py`](src/laclaugpt_visualization/ai26_explore_page.py) → `_explore` | timelines, distributions and label overlap |
| Networks | [`ai26_network_page.py`](src/laclaugpt_visualization/ai26_network_page.py) → `_networks` | source-linked graph preview and private export |
| Records | [`ai26_records_page.py`](src/laclaugpt_visualization/ai26_records_page.py) → `_records` | source evidence and record inspection |
| Reports | [`ai26_reports_page.py`](src/laclaugpt_visualization/ai26_reports_page.py) → `_reports` | existing local reports and evidence links |
| RAG Chat | [`ai26_rag_page.py`](src/laclaugpt_visualization/ai26_rag_page.py) → `_rag` | existing retrieval interface |
| Configuration | [`ai26_configuration_page.py`](src/laclaugpt_visualization/ai26_configuration_page.py) → `_configuration` | visualization settings |
| Hermes | [`ai26_hermes_page.py`](src/laclaugpt_visualization/ai26_hermes_page.py) → `_hermes` | existing research handoff |
| Diagnostics | [`ai26_diagnostics_page.py`](src/laclaugpt_visualization/ai26_diagnostics_page.py) → `_diagnostics` | snapshot and service diagnostics |
| Cyborg Theorist | [`research_assistant_ui.py`](src/laclaugpt_visualization/research_assistant_ui.py) → `render_research_assistant` | optional authorized researcher interface |

The public demo mounts only Explore, Networks and Records. See the [researcher walkthrough](docs/AI26_RESEARCHER_WALKTHROUGH.md).

### The unified workbench — `laclaugpt-visualize` → `app.py`

| Tab | Main file | What it shows |
| --- | --- | --- |
| Monitor | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_monitor_page` | collection and analysis counts for the current view |
| Researcher Review | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_review_page` | one record read in full: summary, evidence, provenance, speech panel |
| Explore | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_explore_page` | label distributions and per-source drill-down |
| Graph Explorer | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_graph_explorer_page` | actor/concept networks; layout and rendering live in `graph_explorer.py` |
| Timeline & Map | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_timeline_map_page` | publication over time and geography |
| Reports | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_reports_page` | human-readable summaries and downloadable reports |
| Research Data | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_research_data_page` | the analysis products behind the charts, as tables |
| Live Status | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_live_status_page` | worker, queue and freshness status |
| Plugin Library | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_plugin_library_page` | optional plugin-rendered tabs; plugin definitions live in `plugins.py` |
| EP24 Improved | [`src/laclaugpt_visualization/app.py`](src/laclaugpt_visualization/app.py) → `_ep24_improved_page` | the historical EP24 view; only mounted when the project is EP24 |

### Separate entry points

| App | Main file | What it shows |
| --- | --- | --- |
| AI26 dashboard | [`src/laclaugpt_visualization/ai26_dashboard.py`](src/laclaugpt_visualization/ai26_dashboard.py) → `run` | the Laskin AI26 dashboard (public demo and private admin profiles); its data helpers are the `ai26_*.py` modules beside it |
| Live steps | [`src/laclaugpt_visualization/live_steps_app.py`](src/laclaugpt_visualization/live_steps_app.py) | the live step-by-step operations view |
| EP24 reprocessed | [`src/laclaugpt_visualization/ep24_reprocessed_app.py`](src/laclaugpt_visualization/ep24_reprocessed_app.py) | the EP24 reprocessing view; logic in `ep24_reprocessed.py` |
| Multimethod Explore | [`src/laclaugpt_visualization/pages/1_AI26_Multimethod_Explore.py`](src/laclaugpt_visualization/pages/1_AI26_Multimethod_Explore.py) | Streamlit multipage: AI26 exploration |
| DNA | [`src/laclaugpt_visualization/pages/2_DNA.py`](src/laclaugpt_visualization/pages/2_DNA.py) | Streamlit multipage: discourse network analysis |
| SNA | [`src/laclaugpt_visualization/pages/3_SNA.py`](src/laclaugpt_visualization/pages/3_SNA.py) | Streamlit multipage: social network analysis |
| Control Plane | [`src/laclaugpt_visualization/pages/Control_Plane.py`](src/laclaugpt_visualization/pages/Control_Plane.py) | Streamlit multipage: local snapshots and operations |
| Graph + Context Explorer | [`src/laclaugpt_visualization/pages/Graph_Context_Explorer.py`](src/laclaugpt_visualization/pages/Graph_Context_Explorer.py) | Streamlit multipage: graph and retrieval context side by side |
| RDF explorer | [`src/laclaugpt_visualization/pages/rdf_explorer.py`](src/laclaugpt_visualization/pages/rdf_explorer.py) | Streamlit multipage: the RDF knowledge graph |
| Knowledge Base | [`src/laclaugpt_visualization/pages/Knowledge_Base.py`](src/laclaugpt_visualization/pages/Knowledge_Base.py) | Streamlit multipage: researcher guide, change ledger and sync state (#330) |

### Where things are

| Directory | What lives there |
| --- | --- |
| [`src/laclaugpt_visualization/`](src/laclaugpt_visualization/) | The application: `app.py` mounts the tabs, `ai26_dashboard.py` is the Laskin dashboard, and one module per concern (data access, filtering, charts, export) |
| [`src/laclaugpt_visualization/pages/`](src/laclaugpt_visualization/pages/) | Streamlit multipage entry points, each started by Streamlit itself |
| [`src/laclaugpt_visualization/ai26_graph_assets/`](src/laclaugpt_visualization/ai26_graph_assets/) | Static assets the AI26 graph views embed |
| [`scripts/`](scripts/) | Deployment, release and verification scripts (not imported by the app) |
| [`tests/`](tests/) | Regression and contract tests, including the isolation guards |
| [`docs/`](docs/) | Researcher-facing notes: methods, acceptance records, operational guides |
| [`tools/`](tools/) | Repository maintenance commands, e.g. `pages_map.py` |

Shared code stays out of the pages: data access in `data.py` and `canonical.py`, filtering in `filter_frame`, configuration in `config.py`, deployment in `admin_profile.py` and the `scripts/` directory, and historical EP24 compatibility in the `ep24_*.py` modules.

<!-- pages-map:end -->

- **Monitor**: near-real-time corpus status, analyzed/awaiting-analysis counts, latest source/analysis timestamps, formations, signifiers, actors and descriptive activity summaries.
- **Researcher Review**: one-record close reading with transcript, OCR, multimodal/frame evidence, human-readable summary, structured analysis fields, provenance, uncertainty, typed corrections, notes and rerun/reprocess requests.
- **Explore**: shared filters, timelines, formation/topic/entity distributions, relation tables and graph-projection inputs.

Counts, model confidence, graph degree and layout are descriptive aids. They do not by themselves establish hegemony, nodal status, empty/floating signification, antagonism or theoretical validity.

The current pipeline also provides SNA visualization as an isolated downstream capability: it renders only an explicit upstream `NETWORK` product, preserves source/evidence provenance, and stays unavailable when Analysis has not supplied a stable network result. Visualization does not compute social ties, centrality, communities, or missing network structure. See `docs/PHASE1_SNA_VISUALIZATION.md`.

## Where to find the dashboard code

Start with the AI26 live dashboard, not the historical dashboards. The table links
directly to the Python functions that render each tab (all under the same package).

| Dashboard tab | Main implementation |
| --- | --- |
| Monitor | [ai26_monitor_page.py](src/laclaugpt_visualization/ai26_monitor_page.py) |
| Explore | [ai26_explore_page.py](src/laclaugpt_visualization/ai26_explore_page.py) |
| Networks | [ai26_network_page.py](src/laclaugpt_visualization/ai26_network_page.py) |
| Records | [ai26_records_page.py](src/laclaugpt_visualization/ai26_records_page.py) |
| Reports | [ai26_reports_page.py](src/laclaugpt_visualization/ai26_reports_page.py) |
| RAG Chat | [ai26_rag_page.py](src/laclaugpt_visualization/ai26_rag_page.py) (private) |
| Configuration | [ai26_configuration_page.py](src/laclaugpt_visualization/ai26_configuration_page.py) (private) |
| Hermes | [ai26_hermes_page.py](src/laclaugpt_visualization/ai26_hermes_page.py) (private) |
| Diagnostics | [ai26_diagnostics_page.py](src/laclaugpt_visualization/ai26_diagnostics_page.py) (private) |
| Cyborg Theorist (when authorized) | [research_assistant_ui.py](src/laclaugpt_visualization/research_assistant_ui.py) |

**From records to charts:** [ai26_dashboard.py](src/laclaugpt_visualization/ai26_dashboard.py)
starts the dashboard, validates the selected deployment and loads the project-specific
snapshot using [ai26_database.py](src/laclaugpt_visualization/ai26_database.py).
[ai26_control.py](src/laclaugpt_visualization/ai26_control.py) handles private Redis coordination, separate from database reads and charts.
[data.py](src/laclaugpt_visualization/data.py) and
[canonical.py](src/laclaugpt_visualization/canonical.py) reconstruct and normalize
canonical records. [ai26_filters.py](src/laclaugpt_visualization/ai26_filters.py)
applies the shared sidebar selection to the loaded window. Each tab receives the
filtered frame and renders it using its own main file, assisted by
[canonical_explore.py](src/laclaugpt_visualization/canonical_explore.py),
[ai26_networks.py](src/laclaugpt_visualization/ai26_networks.py) and
[ai26_research_ux.py](src/laclaugpt_visualization/ai26_research_ux.py).
The Networks tab contains its graph download and evidence-table logic; shared
[canonical_export.py](src/laclaugpt_visualization/canonical_export.py) supports
canonical exports in the generic workbench. The public demo only reads its
approved AI26 bundle and renders Explore, Networks and Records; private export
controls are not enabled.

| Directory | Purpose |
| --- | --- |
| [src/laclaugpt_visualization/](src/laclaugpt_visualization/) | Active Streamlit UI, canonical data adapters, transformations, review and export helpers |
| [src/laclaugpt_visualization/pages/](src/laclaugpt_visualization/pages/) | Generic workbench multipage entry scripts, not the live AI26 tab implementations |
| [configs/](configs/) | Public configuration examples |
| [scripts/](scripts/) and [deploy/](deploy/) | Launch, export, deployment and operational checks |
| [tests/](tests/) | Synthetic fixtures and contract/regression tests |
| [dashboards/](dashboards/) | Historical compatibility dashboards; not active AI26 entry points |
| [docs/](docs/) | Scientific contracts, methodology and operating guides |

The generic local workbench is [app.py](src/laclaugpt_visualization/app.py);
[cli.py](src/laclaugpt_visualization/cli.py) and
[service.py](src/laclaugpt_visualization/service.py) select the configured launch
entry. Runtime data remains outside Git.

## Local same-machine pipeline

```bash
export LACLAUGPT_VIS_ANALYSIS_DATA_DIR=../LaclauGPT-Data-Analysis/data
python -m pip install -e '.[dev]'
laclaugpt-visualize
```

Local operation requires no services: CSV/JSON/JSONL/SQLite plus local filesystem and the SQLite review store are sufficient.

## Privacy and quality

Normal CI is fully synthetic/offline and runs the public-tree privacy guard, Ruff and pytest on Python 3.11, 3.12 and 3.13.

```bash
python scripts/check_public_tree.py
ruff check .
pytest
npm run test:legacy
```

See `AGENTS.md`, `docs/PRIVACY_AND_CONFIGURATION.md`, and `docs/RUNTIME_DATA.md`.

For detailed previous operational instructions, consult the [README history](https://github.com/TomiToivio/LaclauGPT-Data-Visualization/commits/main/README.md) and [repository documentation](docs/). Current configuration and agent rules take precedence.

<!-- project-background:start -->
## Project background and funding

LaclauGPT grew out of research-software work at the **[Helsinki Hub on Emotions, Populism and Polarisation (HEPPsinki)](https://www.helsinki.fi/en/researchgroups/emotions-populism-and-polarisation), University of Helsinki**, and has been developed in connection with the **CO3**, **PLEDGE**, and **ENDURE** international research projects.

<!-- project-logos:start -->
<p align="center">
  <a href="https://www.co3socialcontract.eu/"><img src="https://raw.githubusercontent.com/TomiToivio/LaclauGPT/main/assets/co3-logo.svg" width="180" alt="CO3 project logo"></a>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.pledgeproject.eu/"><img src="https://www.pledgeproject.eu/wp-content/uploads/2024/04/Pledge-Logo.png" height="88" alt="PLEDGE project logo"></a>
</p>
<p align="center">
  <small>CO3 and PLEDGE: European Union funding</small><br>
  <a href="https://european-union.europa.eu/principles-countries-history/symbols/european-flag_en"><img src="https://www.pledgeproject.eu/wp-content/uploads/2024/04/co-funded-by-european-union.png" height="54" alt="European Union funding acknowledgement for CO3 and PLEDGE"></a>
</p>
<p align="center">
  <a href="https://www.endure-project.org/"><img src="https://www.endure-project.org/_inhaltselemente/logo-kurz.png?width=500" height="54" alt="ENDURE project logo"></a>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.aka.fi/"><img src="https://www.aka.fi/globalassets/aka_fi_vaaka_sininen.svg" height="44" alt="Research Council of Finland (Suomen Akatemia) logo"></a>
</p>
<p align="center"><small>ENDURE: University of Helsinki research funded by the Research Council of Finland</small></p>
<!-- project-logos:end -->

- **[CO3 — Continuous Construction of Resilient Social Contracts Through Societal Transformations](https://www.co3socialcontract.eu/)** studies how more democratic, inclusive and resilient social contracts can be built and renewed.
- **[PLEDGE — Politics of Grievance and Democratic Governance](https://www.pledgeproject.eu/)** studies the emotional dynamics of political grievances and democratic governance.
- **[ENDURE — Inequalities, Community Resilience and New Governance Modalities in a Post-Pandemic World](https://www.endure-project.org/)** examines inequalities, community resilience and governance after COVID-19.

**Funding.** CO3 and PLEDGE have been funded in the **Horizon Europe framework of the European Union (2024–27)**. ENDURE was a **Trans-Atlantic Platform funded consortium**; the work at the **University of Helsinki was funded by the Research Council of Finland (2022–25)**.

The original LaclauGPT pipeline was used in the **2024 European Parliament election** research programme to collect and analyse multimodal TikTok and Instagram material across multiple European countries. The present modular framework generalises that work into reusable Data Collection, Data Analysis and Data Visualization components.

<!-- project-background:end -->

## Branch model: main is the development branch until a stable version (2026-12-11)

- **`main` is the up-to-date development and integration branch.** There is no separate integration branch: reviewed pull requests land on `main`, and `main` is the state every agent reads before starting work.
- **`main` becomes stable only when Tomi declares a stable version.** Until then `main` is development; production and reproducible research use a pinned, validated commit or release, and `main` is never deployed automatically.
- **Development branches are named after the issue: `issue-<n>`** (for example `issue-460`), cut from current `main` with one reviewed pull request against `main`. Do not open a second branch for an issue that already has one; work that needs its own branch needs its own issue.
- **All agents working an issue collaborate in that same `issue-<n>` branch.** Fetch it before your first commit, continue on it instead of creating a parallel branch, and push early; check the issue comments before starting and before pushing, state which files you are touching, and pull before you push. Two branches for one issue are two half-answers the reviewer has to join by hand.
- **`develop` and `development` are retired.** Their history is preserved; they are not advanced, synchronized, branched from or merged into, and no pull request targets them.
- **`stable` is reserved** for a version Tomi explicitly declares after validation.
- Agents must not commit directly to `main`, merge their own PRs without human review, or force-push shared branches. Run the existing quality gates and relevant integration tests before requesting review.
- Historical `phase-*`, `feature/*` and legacy branches are archival: read them for history, never develop on them. Manuscript ownership and all privacy, provenance and TOMI-LOCKED rules remain unchanged.
