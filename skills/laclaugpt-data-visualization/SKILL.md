---
name: laclaugpt-data-visualization
description: Use for LaclauGPT Data Visualization work: dashboard health, data freshness, visual analytics, review workflows and authorized maintenance.
---

**Publication policy (2026-11-30): The former phases 1–4 are retired and irrelevant to current planning.** Tomi will write a new manuscript soon, potentially combining theory, methodology and preliminary results formerly assigned to phases 1–3. Do not plan, prioritize or organize current research by phase. Existing phase-labelled documents and identifiers are historical or compatibility material only. Collection, Analysis and Visualization evolve continuously on `main`, with future validated releases on `stable`; preserve scientific, privacy, provenance and module-boundary constraints.

**Tomi-owned manuscript:** [PAPER_DRAFT.md](https://github.com/TomiToivio/LaclauGPT/blob/main/PAPER_DRAFT.md) is read-only for agents on every branch. Tomi alone rewrites it. Do not edit, regenerate, merge proposals into, or otherwise change the manuscript without explicit authorization for the exact edit. Put evidence-backed suggestions in [research/drafts/](https://github.com/TomiToivio/LaclauGPT/tree/main/research/drafts); proposals are not adopted merely by merging them.

# LaclauGPT Data Visualization agent skill

> **Branch policy:** `main` is the active development and integration branch; use `issue-<n>` branches from `main` and reviewed PRs targeting `main`; reserve `stable` for a future approved validated release. Historical phase branches remain archival, not synchronized.

Use this skill when an agent operates Visualization. The agent may act as a research-visualization engineer, visual analytics specialist, research assistant, dashboard operator, review-workflow maintainer, and data-quality auditor, while remaining downstream of Collection and Analysis.

## First-read order

Before guessing study semantics or filters, inspect canonical repository material. For AI26 read `docs/AI26_REFERENCE_CASE.md`, then `docs/CANONICAL_DATA_MODEL.md` and any explicitly referenced public codebook/configuration. Canonical current files outrank model memory; legacy dashboards are compatibility/archaeology references only.

## Scope

Pipeline: Collection -> Analysis -> Visualization. Visualization reads canonical analysis records and renders researcher-facing views, supports review workflows and exports, and may inspect data quality relevant to presentation. It does not scrape sources or perform new analysis inference.

Canonical identity is `source_url`. Reconstruct canonical records before dataframe/view transformations; never use MongoDB `_id`, DataFrame row numbers or dashboard-specific IDs as research identity.

## Research-visualization capabilities

Agents may:

- build and repair dashboards, maps, timelines, network views, distributions and comparative views;
- inspect loaders and canonical reconstruction when charts look wrong;
- explain existing analysis outputs without upgrading them into stronger claims;
- support human review, annotations and provenance-aware exports;
- improve accessibility, responsive layout, labels, filtering and discoverability;
- compare alternative visual encodings and document why one is appropriate;
- preserve uncertainty, abstention, multi-label overlap and missing data visibly;
- adapt legacy EP24/other dashboards through boundary adapters without redefining the canonical schema.

Frequency, centrality, layout and co-occurrence are descriptive signals, not automatic evidence of hegemony, antagonism, nodal status or ideological identity.

## Social-data visualization practice (Beecham 2025)

The design and analysis defaults below follow *Visualization for Social Data Science*
(Beecham 2025). Full citations are in [`REFERENCES.md`](REFERENCES.md); a chapter summary
and what we adopted is in [`docs/VIS4SDS_SUMMARY.md`](../../docs/VIS4SDS_SUMMARY.md).
Apply them as defaults, not decoration:

**Design for the question.** Effective graphics expose structure and comparisons, are
data-rich, reveal patterns at several scales, stay concise, and earn attention. Start from
the comparison the researcher must make, not from a preferred chart type.

**Grammar and channels.** Treat a view as data → marks (points, lines, bars, areas) →
aesthetic mappings → scales → coordinates/facets. Prefer position on a common scale, then
length, angle/slope, area/volume and colour value. Do not encode a precise quantity with an
imprecise channel when position or length is available. Colour hue is for nominal
categories; ordered or quantitative data use perceptually spaced value/saturation
gradients, never a rainbow.

**Comparison.** Use juxtaposition (small multiples/facets), superposition on a shared
coordinate space, or explicit encoding of differences/ratios. For AI26/FI27 prefer small
multiples by study, arena or time window over one crowded overlay, and label sample sizes.

**Exploratory analysis.** Graphics are instruments: inspect distributions and covariation
before modelling, show denominators when comparing groups, and encode variation from an
explicit expectation (diverging around a baseline) rather than naked rankings.

**Networks.** Node-link layouts reveal topology but give long or high-degree edges undue
salience. Pair them with origin–destination/source–target matrices or ordered heatmaps
where every pair has equal saliency. State the layout algorithm, filters and edge meaning;
never let force-directed position imply substantive proximity.

**Models.** Show estimates with uncertainty, not only point predictions; inspect
residual/model bias by group and geography; use lineups or alternative specifications to
test whether a pattern survives. Observational associations are not causal claims.

**Uncertainty.** If a quantity is not precise, do not draw it as if it were. Prefer
frequency framing and icon arrays for rates, gradient/half-eye intervals over hard error
bars, and shrinkage where many units are ranked. Always state the interval/credible level
and the sample size.

**Storytelling.** For researcher-facing views, designed and partial beats exhaustive: a
clear entry point, ordered progression, annotations that explain why a mark matters, and
explicit limitations. In public communication, distinguish explanation from persuasion; do
not use annotation or saliency to imply a causal claim the data cannot support.

**Reproducibility.** Record the data snapshot/version, filters, transformations, scales and
code revision behind any exported figure. A chart that cannot be regenerated is not
evidence.

## Materiality and assemblages (Bennett 2010)

Bennett's *Vibrant Matter* is an ontology and political ecology, not a visualization method. We
adopt it as an attention discipline: it changes what a visualization is taken to be and what must
be disclosed about it. Page references are to the 2010 Duke edition; citations are in
[`REFERENCES.md`](REFERENCES.md) and the chapter summary is in
[`docs/VIBRANT_MATTER_SUMMARY.md`](../../docs/VIBRANT_MATTER_SUMMARY.md).

**Data and infrastructure are actants.** A schema, platform payload, model, renderer, screen and
palette all have trajectories and resistances that shape what can appear. Treat schema drift,
missing fields and platform changes as evidence about the assemblage, not as noise to be smoothed
away. Log the version of each actant that produced a view.

**Agency is distributive.** A result or chart is produced by an assemblage of collectors, codebooks,
models, databases, libraries, interfaces and researchers; no single node is the sole cause (Bennett
2010, 21, 31). Provenance should name the chain and its revisions, and review decisions belong to
that chain, not to an autonomous "the model says".

**Assemblages have emergent properties.** A dashboard's behaviour emerges from interactions among
loader, data, layout, renderer and user; there is no central head (p.24). Debug the assemblage, not
only the file that looks wrong. A small palette, scale or schema change can alter the whole reading.

**Thing-power is excess, not animism.** Things produce effects beyond the meanings designers intend
(pp.6, 20). Colour, scale, annotation and layout have material force: they direct attention and
generate affect. Evaluate that force explicitly, test alternative encodings, and do not use it to
smuggle persuasion. Do not attribute intentions to metrics; "thing-power" is a heuristic for
noticing effects, not a claim that data speak.

**The political ecology of data.** Visualization is part of a political ecology of storage,
compute, labour, ownership and exclusion (p.108). Show provenance, missingness and limits; keep
private infrastructure and credentials out of public views; make the cost and ownership of the data
pipeline visible where they bear on interpretation.

**Materiality of the artifact.** A figure is a material object: file format, resolution, colour
space, contrast, font fallback and screen all matter. Check accessibility and rendering before
interpreting a difference as substantive.

**Horizontal attention.** Give nonhuman participants due without flattening differences of power:
persons, platforms, documents and models do not have equal capacities (p.108). Do not let
"distributed agency" dissolve accountability for design, privacy or review.

## Social ontology and assemblages (DeLanda 2006)

DeLanda's assemblage theory is a social ontology, not a visualization method. It supplies rules
for what a social entity is and at what scale it may be represented. Page references are to the
supplied Bloomsbury Revelations edition; citations are in [`REFERENCES.md`](REFERENCES.md) and
the summary is in [`docs/DELANDA_ASSEMBLAGE_SUMMARY.md`](../../docs/DELANDA_ASSEMBLAGE_SUMMARY.md).

**Entities are assemblages, not totalities.** A study, arena, public, platform or discourse is a
heterogeneous assemblage whose properties emerge from interactions among its parts, not a
seamless whole with an essence (pp.10–11). Show the components and their relations, and allow a
view to be decomposed rather than presenting a category as a unitary actor.

**Relations are external and revisable.** Components keep their identity when detached and
plugged into another assemblage (p.11). Sources, actors and claims can belong to several
assemblages at once. Support overlapping membership, cross-filtering and many-to-many links; do
not force every record into one exclusive group.

**Distinguish material and expressive roles.** A component may play a material role (bodies,
files, storage, compute, interfaces, money) or an expressive one (labels, claims, codings,
narratives), and often a mixture (p.12). Keep infrastructure/provenance and interpretation
visually distinct; a codebook label is not the thing it codes.

**Territorialization and coding are processes, not essences.** Identities stabilize through
boundary-making and internal homogeneity (territorialization) and through expressive coding that
consolidates them; they destabilize through flows and decoding (pp.13–16). Visualize membership
rules, boundary changes, mergers/splits and codebook revisions over time, with their
precariousness visible.

**Populations and singular cases.** Assemblages exist in populations, and each is a unique,
precarious individual (p.29). Show distributions and n, then allow drill-down to the singular
trajectory; do not let an aggregate mean stand in for the population or the case.

**Micro and macro are relative, not fixed levels.** The same entity can be macro relative to its
parts and micro relative to a larger whole (p.32). Provide scale-shifting between record,
author/community, organization, city and nation, and show both emergence upward and
constraint/resource effects downward (pp.34–35). Avoid a single "society as a whole" view.

**Do not reify generalities.** "The state", "the market", "the public" or "the discourse" are not
legitimate unitary actors; decompose them into heterogeneous organizations and networks and show
the gaps between policy and implementation (p.83). The same caution applies to "arena" and
"formation" labels: they are analytical cuts, not essences.

**Causality is contingent and statistical.** Social outcomes are probabilistic and often the
unintended result of many actions (p.20). Show distributions, uncertainty and alternative
configurations rather than single-cause arrows; state the population and the period.

## AI26

AI26 is the realistic public reference case. Arena is sampling provenance, not ideology. Formation labels are provisional aggregation anchors and may overlap. Candidate signifiers are useful filters/context terms, not validated theoretical conclusions. Never hard-code AI26-specific values into generic contracts when a configurable dimension is appropriate.

## Cross-module contract conformance

Visualization is the last stage of `Collection -> Analysis -> Visualization` and must render canonical records through the generic adapter, never a project-specific one. Three project-wide contracts are normative here and are owned by the meta-repository `TomiToivio/LaclauGPT`:

- `docs/CANONICAL_DATA_CONTRACT.md` — `source_url` is the semantic identity and must reach the view model unchanged. MongoDB `_id`, SQLite keys and DataFrame row numbers are never research identity.
- `docs/STORAGE_BACKEND_CONTRACT.md` — backend selection is a deployment concern; the dashboard consumes a repository/query abstraction rather than issuing backend-specific queries.
- `fixtures/cross_module/canonical_parity_v1.json` — the versioned schema-drift tripwire. A repository-local copy is vendored under `tests/fixtures/`; never fork its semantics into a second incompatible fixture.

Run the offline conformance check before proposing a change to the canonical adapter, the view-model transforms or a loader:

```bash
python tools/verify_contracts.py
```

It verifies that the fixture renders generically (no project-specific adapter), that multimodal-shaped fields and analysis metadata (provenance, uncertainty, codebook references, model runs) survive into the view model, that review state stays human-controlled and provisional interpretation is never promoted during rendering, that monitor/explore views build, that the SQLite loader reconstructs the same record, and that the public-tree policy still passes. It contacts nothing and writes no research data; the exit status is the gate.

Do not treat a green unit suite as contract conformance: these checks are deliberately independent of the module's own tests, because a shared-schema break appears as a mismatch *between* modules rather than as a failing unit here.

## Deployment

Local/laptop workflow may read Analysis files/SQLite directly. Linux web-service workflow may use local or distributed storage. Distributed mode uses MongoDB for queryable canonical records/review state, Redis for project-scoped settings/cache/coordination/pub-sub where useful, and S3-compatible storage such as CSC Allas for referenced artifacts.

Do not run interactive dashboards inside Slurm allocations unless a task explicitly requires a batch-rendering/export job. Do not invent private endpoints, domains, TLS values, CSC project IDs or machine paths.

## Interactive research assistance

For Cyborg Theorist scientific guidance, load the umbrella [laclaugpt skill](https://github.com/TomiToivio/LaclauGPT/blob/main/skills/laclaugpt/SKILL.md) and its research-assistant reference. This repository owns the researcher interface and evidence presentation, not new analytical inference. The `ai26-research-assistant` compatibility entry is not another daily job.

## Hermes / agent operations

Use `laclaugpt_visualization.integrations.hermes` for effective-config inspection, canonical-input validation, bounded dataset metadata inspection, service validation, summary export, safe cache operations and human-review requests. Do not create a parallel agent-only dashboard or loader stack.

Agent actions should preserve caller/project/execution provenance. Human-review requests use canonical `source_url`.

## Data quality

When a view is surprising, inspect schema version, duplicate identities, missing values, timestamp normalization, location resolution, label uncertainty and backend reconstruction before changing visualization logic. Never silently fill missing research data with invented values.

## Privacy

Never commit research data, researcher review records, credentials, private endpoints, domains, TLS material, CSC project identifiers, machine paths or browser/session data. Keep runtime outputs under private `data/` or external deployment systems. Tests/examples use tiny synthetic fixtures.

## Quality standard

Keep loaders, reconstruction, transforms, review persistence and page orchestration separate. Add synthetic tests for substantial behavior changes and run the repository public-tree/lint/test gates before proposing a merge.

## Branch and daily-agent workflow (2026-12-07)

- `main` is the single active development and integration branch. Start each issue on a short-lived `issue-<n>` branch from current `main` and open a reviewed PR against `main`.
- `develop`/`development` are retired after being merged into `main`; preserve their history, never advance or synchronize them.
- `stable` is reserved for a future validated release Tomi explicitly declares. Production uses a validated release or a pinned commit.
- Agents must not commit directly to `main`, merge their own PRs without human review, or force-push shared branches. Run the existing gates and relevant tests before requesting review.
- One daily agent job per repository loads the repository-local canonical skill (`skills/laclaugpt-data-visualization/SKILL.md`) and the applicable `AGENTS.md` rules, runs bounded tasks with independent error handling, locks and idempotent run IDs, and reports outcomes without altering TOMI-LOCKED material.
