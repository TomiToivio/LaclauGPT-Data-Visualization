# Summary — *A New Philosophy of Society: Assemblage Theory and Social Complexity* (DeLanda 2006)

Source: Manuel DeLanda, *A New Philosophy of Society: Assemblage Theory and Social
Complexity* (London: Continuum, 2006; Bloomsbury Revelations edition, 2019), 147-page PDF.
Page references below are to the supplied edition and were checked against it.

This is a work of social ontology, not a visualization manual. The skill uses it to decide
what counts as a social entity, how entities relate across scales, and what a view must not
reify. The translation is this project's interpretation, not a claim that DeLanda wrote about
dashboards.

## Core argument

DeLanda proposes a realist social ontology in which social entities are **assemblages**:
heterogeneous wholes whose properties emerge from interactions among their parts. They are
not totalities whose parts are constituted by the whole (relations of interiority), and they
are not instances of fixed essences. The book develops this alternative through three
dimensions — material/expressive roles, territorialization/deterritorialization, and
coding/decoding — and then applies it from persons and networks up to organizations,
governments, cities and nations.

Key passages the skill relies on:

- **Relations of exteriority** — "a component part of an assemblage may be detached from it
  and plugged into a different assemblage in which its interactions are different" (p.11).
  Assemblages are "wholes characterized by relations of exteriority" (p.11).
- **Material and expressive roles** — components run "from a purely material role at one
  extreme of the axis, to a purely expressive role at the other extreme"; the roles are
  variable and may occur in mixtures (p.12).
- **Territorialization / deterritorialization** — processes that "define or sharpen the
  spatial boundaries of actual territories" or increase internal homogeneity, versus processes
  that destabilize boundaries or increase heterogeneity (p.13).
- **Coding / decoding** — a "second articulation, consolidating the effects of the first and
  further stabilizing the identity of assemblages" (p.16).
- **Populations** — recurrent processes "synthesize entire populations of assemblages" (p.19);
  each assemblage is a "unique, singular individual" whose identity is produced and precarious
  (p.29).
- **Relative micro/macro** — "the terms 'micro' and 'macro' should not be associated with two
  fixed levels of scale but used to denote the concrete parts and the resulting emergent whole
  at any given spatial scale" (p.32).
- **Emergence and downward causation** — emergent wholes "are real because they are causal
  agents capable of acting back on the materials out of which they are formed" (Bhaskar, quoted
  p.34); explanation needs both micro→macro and macro→micro mechanisms (pp.34–35).
- **Against reified generalities** — "the state" and similar generalities are "not legitimate
  ontological entities" and are too monolithic to capture the heterogeneous organizations and
  relations of exteriority involved (p.83).
- **Statistical causality** — with populations, causality becomes statistical rather than
  "same cause, same effect, always" (p.20).

## Chapter map

- **Introduction (pp.1–8)** — social ontology, realism, conception-independence, and the
  problem of classifications that create their own referents.
- **1. Assemblages against Totalities (pp.9–26)** — relations of interiority vs exteriority;
  material/expressive roles; territorialization and coding; populations; linear, catalytic and
  statistical causality.
- **2. Assemblages against Essences (pp.27–46)** — anti-essentialism; unique singular
  individuals; possibility spaces and the "diagram"; taxonomy vs ontology.
- **3. Persons and Networks (pp.47–66)** — subjectivity as an assemblage; Hume and association;
  Goffman's conversations; communities, interpersonal networks, alliances and social movements;
  Bourdieu's fields.
- **4. Organizations and Governments (pp.67–92)** — authority structures; material enforcement
  and expressive legitimacy; bureaucracies; government hierarchies; the gap between policy
  formulation and implementation.
- **5. Cities and Nations (pp.93–118)** — cities as assemblages of neighbourhoods, networks and
  organizations; segregation and territorialization; markets, nations and territorial states.

## What the visualization skill adopted

- **Assemblages, not totalities.** Treat a study, arena, public, platform or discourse as a
  heterogeneous assemblage; show components and relations and allow decomposition instead of
  presenting a category as a unitary actor.
- **External, revisable relations.** Sources, actors and claims can belong to several
  assemblages; support overlapping membership, cross-filtering and many-to-many links rather
  than forcing one exclusive group.
- **Material vs expressive roles.** Keep infrastructure, files, storage, compute and interfaces
  visually distinct from labels, claims, codings and narratives; a codebook label is not the
  thing it codes.
- **Territorialization and coding as processes.** Show boundary-making, homogeneity, mergers,
  splits and codebook revisions over time; identity is stabilized and precarious, not given.
- **Populations and singular cases.** Show distributions and n, then allow drill-down to the
  individual trajectory; do not let an aggregate mean stand in for the population or the case.
- **Relative scales.** Provide scale-shifting between record, author/community, organization,
  city and nation, and show both upward emergence and downward constraints/resources. Avoid a
  single "society as a whole" view.
- **No reified generalities.** Decompose "the state", "the market", "the public" and "the
  discourse" into heterogeneous organizations and networks; apply the same caution to "arena"
  and "formation" labels.
- **Statistical causality.** Show distributions, uncertainty and alternative configurations
  rather than single-cause arrows; state the population and period.

## What was not adopted

- **The ontology as an empirical finding.** Assemblage theory is a philosophical framework,
  not evidence about AI26/FI27 or a license to label any cluster an "assemblage" without
  showing its components and relations.
- **DeLanda's historical and speculative claims** about cities, markets, nations or the
  virtual "diagram" — they illustrate the framework, not this project's cases.
- **A replacement for visualization methods.** Encoding, comparison, uncertainty and
  storytelling rules still come from the visualization literature (Beecham 2025 and its
  references); DeLanda changes the entity and scale model, not the chart grammar.

## Consequences for this repository

- View models should support many-to-many membership (a source in several formations; an actor
  across arenas) instead of a single exclusive label.
- Network and hierarchy pages need a scale control (record → author/community → organization →
  city/nation) and should show both composition and contextual constraint.
- Codebook and label histories belong in the interface where they affect interpretation; a
  label's revision is part of the evidence.
- Population views must show n and variation; drill-down to the singular record is a first-class
  path, not an afterthought.
- "Arena", "formation" and "public" should be presented as analytical cuts with provenance, not
  as essences or unitary actors.

## Limits

DeLanda's book is a work of social ontology with illustrative historical material, not an
empirical methods text. Using it for visualization is analogical; the rules above are design
commitments, and they should be labelled as such in public writing. Citations are in
[`skills/laclaugpt-data-visualization/REFERENCES.md`](../skills/laclaugpt-data-visualization/REFERENCES.md).
