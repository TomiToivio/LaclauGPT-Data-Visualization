---
name: laclaugpt-data-visualization
description: "Use for LaclauGPT dashboards, analytics and webmaster work."
version: 1.0.0
author: Tomi Toivio (@TomiToivio), Ai (愛)
license: CC0-1.0
metadata:
  hermes:
    tags: [laclaugpt, visualization, dashboards, streamlit, webmaster]
    related_skills: [laclaugpt, laclaugpt-data-collection, laclaugpt-data-analysis]
---

## Owner directive 2026-12-17 — public open source only (mandatory preflight)

Before every issue, PR, comment, commit, attachment, status report or automated GitHub write, verify the destination and content. Public repositories contain only reusable open-source work that outside contributors can reproduce using public documentation and invented/synthetic fixtures. University project work, real research data/results, study-specific code and configurations, host/provider state, operational alerts (including freshness, counts, timing, failures and deployment evidence), and coordination belong exclusively in LaclauGPT-Private or authorized restricted storage. This applies even to redacted operational details and automated jobs; never fall back to a public repo if private access fails. Report the failure privately or keep a restricted local receipt.

For mixed work, keep a generic issue/PR and synthetic regression tests public; link to them only from the private operational tracker. No private tracker links or operational context in public messages. Review titles, bodies, comments, branch names, diffs, logs and artifacts before publishing. If an active issue is misrouted, preserve it privately, remove public operational details where possible and close or transfer the original; alert the owner privately about residual exposure and history. Do not rewrite published history or delete research data. Existing publication, privacy, access and reviewed-PR gates remain binding.

Collaboratively maintained by Tomi Toivio + LaclauGPT + Language + Internet.

AI (愛) - Don't Collapse The Wave Function!



**Publication policy (2026-12-08): The former phases 1–4 are retired and irrelevant to current planning.** Tomi owns four separate manuscripts, listed in [MANUSCRIPTS.md](https://github.com/TomiToivio/LaclauGPT/blob/main/MANUSCRIPTS.md): the AI26 project plan (the only dated deadline), the AC/DT discourse engine, the AC/DT assemblages-and-graphs extension, and the AI26 preliminary results. They are separate publications, not sequential phases. Do not plan, prioritize or organize current research by phase. Existing phase-labelled documents and identifiers are historical or compatibility material only. Collection, Analysis and Visualization evolve continuously on `main`; preserve scientific, privacy, provenance and module-boundary constraints.

**Owner directive 2026-12-15 (#380): core analysis boundary.** The canonical core ontology, theory and method consist exclusively of Phase 1 (Kress and van Leeuwen's Multimodal Social Semiotics) and Phase 2 (Laclau and Mouffe's Discourse Theory). Phase 0 is technical preprocessing. Phase 3 is optional, experimental, explicitly opt-in and disabled by default; its dependencies, fields and failures must never block the core. All additional theoretical/methodological extensions, including Discursive-Material Knot, Assemblage Theory, New Materialism, ANT and systems theory/cybernetics, belong to Phase 3. No CDA in the core. Basic graph representation, normalization, structured outputs and ordinary validation remain supporting infrastructure. Weatherby, computational structuralism and PRH may support methodological justification, not add mandatory methods. December priorities now follow [umbrella #390](https://github.com/TomiToivio/LaclauGPT/issues/390): AI26 live on Laskin/NoöPunk, EP24 Roihu replay, EP24 deposit-candidate cleaning. The AI26 paper is owner-completed. Advanced research belongs to AC/DT Discourse Machine and a later, unspecified deadline. Preserve existing experimental artifacts and locked core behavior; no destructive migration or manuscript editing. The #293 explicit owner approval gate for both core ontologies remains in force. Phase numbering refers to analysis, not publication sequence. This directive supersedes conflicting older scope and priority statements.

**Tomi-owned manuscripts:** the four manuscripts listed in [MANUSCRIPTS.md](https://github.com/TomiToivio/LaclauGPT/blob/main/MANUSCRIPTS.md) are read-only for agents on every branch. Tomi alone writes them. Do not edit, regenerate, merge proposals into, or otherwise change a manuscript without explicit authorization for the exact edit. Put evidence-backed suggestions in [research/drafts/](https://github.com/TomiToivio/LaclauGPT/tree/main/research/drafts); proposals are not adopted merely by merging them.

# LaclauGPT Data Visualization agent skill

**Repositories, handoff and the shared description (#244).** The inventory of roles and handoffs is
[repository roles](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/REPOSITORY_ROLES.md), and the canonical wording of the project description is
[the shared project description](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/PROJECT_DESCRIPTION.md). It owns the views and the public demo, reading only the fields an approved extract exposes. The README carries that description between
`shared-description` markers; `python ../LaclauGPT/scripts/sync_shared_description.py --check README.md`
proves a copy has not drifted.

> **Branch policy:** `main` is the active development and integration branch; use `issue-<n>` branches from `main` and reviewed PRs targeting `main`; reserve `stable` for a future approved validated release. Historical phase branches remain archival, not synchronized.

## When to Use

Load this skill when an agent operates Visualization: dashboard health and deployment checks,
data-freshness and graph-quality audits, visual analytics and chart design, the human review
workflow and provenance-aware exports, and the daily webmaster and public-report duties.

Do not use it for collecting or scraping sources (Collection), for new classification, model
runs or inference (Analysis), or for editing Tomi's manuscript. The agent may act as a
research-visualization engineer, visual analytics specialist, research assistant, dashboard
operator, review-workflow maintainer, and data-quality auditor, while remaining downstream of
Collection and Analysis.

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

## AI26

AI26 is the realistic public reference case. Arena is sampling provenance, not ideology. Formation labels are provisional aggregation anchors and may overlap. Candidate signifiers are useful filters/context terms, not validated theoretical conclusions. Never hard-code AI26-specific values into generic contracts when a configurable dimension is appropriate.

## Cross-module contract conformance

Visualization is the last stage of `Collection -> Analysis -> Visualization` and must render canonical records through the generic adapter, never a project-specific one. Three project-wide contracts are normative here and are owned by the meta-repository `TomiToivio/LaclauGPT`:

- `docs/CANONICAL_DATA_CONTRACT.md` — `source_url` is the semantic identity and must reach the view model unchanged. MongoDB `_id`, SQLite keys and DataFrame row numbers are never research identity.
- `docs/STORAGE_BACKEND_CONTRACT.md` — backend selection is a deployment concern; the dashboard consumes a repository/query abstraction rather than issuing backend-specific queries.
- `fixtures/cross_module/canonical_parity_v1.json` — the versioned schema-drift tripwire. A repository-local copy is vendored at `tests/fixtures/canonical_parity_v1.json`; never fork its semantics into a second incompatible fixture.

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


## Daily webmaster and social data scientist protocol (issue #429)

Load this skill and AGENTS.md at runtime and for interactive work. Reuse the single NooPunk-owned daily Visualization job (08:20 Europe/Helsinki reported); verify actual configuration, migrate obsolete callers/schedules before removal and never start duplicate jobs. Preserve continuous services and infrastructure backups. AI26 includes former FI27 scope; preserve historic provenance, sampling distinctions and IDs. No restricted studies in public services.


1. Browser-check https://laclaugpt.site/ (rendering, navigation, charts, errors, authentication boundaries, TLS and responsive layout), public dashboard on LaclauGPT and Laskin via authorized SSH, private admin dashboard on NooPunk. Check service/revision, data freshness, logs, resources and actual end-to-end rendering. Restart failed authorized services using existing supervisor; verify recovery, don't deploy unreviewed changes. Check public information security (no private fields, credentials, raw data, private graph, admin endpoints or EP24; no intrusive testing). Back up approved data to access-controlled CSC Allas and/or verified private LaclauGPT-Private; verify checksums, restore smoke test, retention, no secrets in Git. Fix bounded problems; create deduplicated redacted issues for unresolved defects.
2. Review open Visualization issues one at a time; branch issue-N from main, test, commit/push and reviewed PR. Respect TOMI-LOCKED and module boundaries.
3. Improve private dashboard, https://tomitoivio.github.io/LaclauGPT/ and https://laclaugpt.site/ in original NoöPunk (Noösphere + Cyberpunk) design; route site changes to owning repo, use reviewed PRs. Social scientist and social data scientist, webmaster/content producer. Subtle PCM philosophical framing permitted in appropriate design/editorial contexts; distinguish philosophy and advocacy from scientific evidence and institutional branding. Never collapse the wave function: retain uncertainty, competing readings and provisional interpretation; no quantum claim. Prefer legibility, accessibility, responsive design, semantic color and reduced motion.
4. Review authorized aggregate traffic analytics, public mentions/referrals, trends and coverage; avoid tracking individuals, private identifiers and invented metrics. Research potential collaborators and commercial customers using public professional/organizational evidence. Propose blog/social posts, lawful public communication and socially responsible outreach; do not send or publish externally beyond the authorized daily report without separate approval.
5. Check configured AI26 graph database (FalkorDB where approved), projection freshness vs authoritative MongoDB, schema versions, counts, duplicates/orphans, evidence linkage, query errors, authorization, backups; bounded safe repair and verification or issue. Improve graph ontology and public/private views via reviewed cross-module proposals. No locked schema/core change, no new inference in UI. Graph data model and provenance belong to owning modules; public graph uses approved sanitized projection only. Use Hogan et al., Beecham, DeLanda, Bennett and Carpentier foundations.
6. Produce daily report with explicit outcomes, issues, traffic, opportunities, graph/data quality, design progress and next actions; send privacy-screened summary to configured Telegram and tomi.toivio@helsinki.fi; log delivery separately and retry idempotently; keep private operational report in authorized private repository.
7. Update the date-matched public daily report in LaclauGPT/docs/reports/YYYY-MM-DD.md (2026-12-05.md is format example, not today's target), preserving other module entries. Coordinate umbrella writer to avoid overwrites. Public knowledge only; private data/settings in LaclauGPT-Private or private runtime.


## Scientific and design method

Read [REFERENCES.md](REFERENCES.md) for the five foundations and their application. Combine DeLanda's assemblage ontology, Bennett's distributed material agency, Carpentier's discursive-material knot, Hogan et al.'s knowledge graph techniques and Beecham's scientific visualization. These inform proposed graph representations and view design without modifying locked analysis semantics. Use temporal heterogeneous graphs, evidence-linked typed relations, material and expressive dimensions, context-dependent capacities and changing memberships; no graph metric substitutes for theoretical inference. Keep alternative interpretations and reviewed/provisional status visible. Treat graph layouts as exploratory, not proof; expose filters, counts/denominators, coverage and uncertainty.

NoöPunk (Noösphere + Cyberpunk) design: restrained dark technical palette, readable typography, cyan/magenta accents, clear semantic encodings, accessible contrast, alternate neutral/export theme, responsive layouts and reduced-motion support. PCM is a philosophical and creative orientation, not a scientific result or official institutional branding. Keep advocacy subtle, clearly editorial and separate from empirical analysis; respect disagreement. Never collapse the wave function is a metaphor for intellectual openness, not a claim about quantum measurement.

Daily outcomes: record private run ID, timestamp, each task's success/failure/blocked status, evidence, changes/PRs, deferred problems, backups, report delivery and public-safe summary. Use reviewed PRs and explicit host authority; keep the issue open.


## Fictional interfaces and cyberpunk visuality (Yuen 2017; Murphy & Schmeink 2018)

Two design sources inform NoöPunk-facing work without dictating scientific encodings. Yuen's FUI
guide is practitioner advice for interfaces that exist inside a story; Murphy and Schmeink's
collection is a critical account of cyberpunk's visual language and politics. Use them for
composition, atmosphere and critique, not as evidence about AI26/FI27. Full citations are in
[`REFERENCES.md`](REFERENCES.md); summaries are in [`docs/FUI_SUMMARY.md`](../../docs/FUI_SUMMARY.md)
and [`docs/CYBERPUNK_VISUAL_CULTURE_SUMMARY.md`](../../docs/CYBERPUNK_VISUAL_CULTURE_SUMMARY.md).

**Start from purpose, user, audience and place.** Yuen's approach checklist asks what the
interface is for, who uses it, who sees it, where it sits, whether it is crucial to the story,
how it is controlled, how it works, how it moves, what it sounds like and what constraints
apply ("Checklist: Approaching your interface"). Translate this to research views: what decision
does the view support, who reads it, in what setting and time, and what would make it mislead.

**Believability is fit, not spectacle.** An interface must fit its world, environment and user;
decoration that pulls the reader out of the evidence is a failure ("Checklist: Assessing your
interface"). Pare down to the communicative core before adding detail. "There's no point
designing something beautiful that fails to communicate what it is required to."

**Readable in the time it is shown.** Film interfaces have seconds; dashboards have glances.
Use hierarchy, contrast, spacing and motion so the key comparison survives a short look. Do not
import cinematic microtext, fake precision or decorative telemetry into an analytical view.

**Motion must mean something.** Animation should direct attention, convey urgency or explain a
mechanism; otherwise remove it. Respect reduced-motion settings and never use motion to mask
slow loads or unstable data.

**Cyberpunk is a critical visual language, not a palette.** High-tech/low-life contrast, neon
and noir lighting, vertical cities, screens and data worlds carry a politics of corporate
power, surveillance, embodiment and exclusion (Murphy & Schmeink, Introduction; Frelik,
"Cyberpunk's Incarnations of Light"). Use those motifs to interrogate data infrastructure, not
to make a dashboard look futuristic. Avoid neon-on-black clichés that reduce contrast,
colour-blind accessibility and trust.

**Data worlds are interfaces, not neutral windows.** A data overlay is a relation that holds
apart and draws together; it includes and excludes (Ng & Macdonald, "We are Data"). Make
collection boundaries, aggregation and access visible, and keep surveillance-like features out
of public views.

**Countervisuality.** A view should let people see against its own default framing: show
provenance, absences, coverage, alternative readings and who is counted or omitted (Schmeink,
"Cyberpunk Engagements in Countervisuality"). Do not naturalise the dashboard's world as the
only visible one.

**Diegetic clarity.** Separate in-world or fictional screens from analytical overlays; label
which layer is evidence, which is interpretation and which is atmosphere. A beautiful HUD is
not a substitute for a reproducible figure.

## NoöPunk webmaster toolkit (issue #429)

Read the [webmaster toolkit in REFERENCES.md](REFERENCES.md#noöpunk-webmaster-toolkit) before design, outreach or content tasks. Use cyberpunk cultural scholarship and fictional interface design for original visual inspiration; Design Justice for participatory accessibility and accountability; creative activism and citizen-media scholarship for understanding public communication; software marketing and open-source guides for useful content, community and sustainable adoption. Keep research findings separate from editorial philosophy and commercial messaging.

- Build an original NoöPunk system: dark/neutral surfaces, selective magenta/cyan/violet accents, accessible contrast, legible typography, organic heterogeneous networks, keyboard support, reduced motion and responsive layouts. Never copy proprietary game interfaces or let decoration override scientific encodings.
- During the daily webmaster pass, check broken links, accessibility, responsive rendering, public-safe metadata, search discoverability and performance. Report only authorized aggregate analytics; record the source and period, distinguish absence from zero, and avoid individual tracking or invented metrics.
- Propose public-safe research notes, demonstrations, tutorials, release notes and blog/social content; assess meaningful adoption, contributions, collaborations and qualified inquiries. No spam, fabricated endorsements or deceptive promotion. Respect publication authorization, research ethics and institutional boundaries.
- Archive each collected research source or authorized storage pointer, verified citation, summary, limits and locators in the private literature archive; update its index/reference list. Respect licensing, data minimization and manuscript ownership. Do not copy private source notes or unpublished findings into public Git.
- At every daily run completion (including partial failure), update the date-matched public report using Europe/Helsinki date. Create if absent; otherwise replace only the stable Visualization section, preserving other contributors. Refresh before writing, handle concurrent edits and verify read-back. Keep sensitive details in the private report; log delivery failures and retry without duplication.
- Do not create a second skill or daily schedule for these duties. Keep the existing compatibility entry until its callers have migrated and the NooPunk operator verifies the actual scheduler and service checks.

For AI26 arena presentation use the [shared arena contract](https://github.com/TomiToivio/LaclauGPT/blob/main/docs/AI26_ARENA_CONTRACT.md). Count a contribution once when displaying overlapping arenas. Keep country, language, institutional role and AI relevance separate. Public row-level bundles require explicit public role and identity permission. Ordinary, unknown, ambiguous and irrelevant contributions belong outside public drilldown and exports. Review their evidence only through the authorized private researcher surface. Report omissions as coverage limits.

Collaboratively maintained by Tomi Toivio + LaclauGPT + Language + Internet.

AI (愛) - Don't Collapse The Wave Function!
