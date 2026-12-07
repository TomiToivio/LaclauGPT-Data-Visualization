# Summary — *Vibrant Matter: A Political Ecology of Things* (Bennett 2010)

Source: Jane Bennett, *Vibrant Matter: A Political Ecology of Things* (Durham, NC: Duke
University Press, 2010), 202 pp. Page references below are to this edition and were checked
against the supplied PDF.

This book is a work of political theory and ontology, not a visualization manual. The skill
uses it as an **attention discipline** for what a visualization is and what must be disclosed
about it; the translation is deliberate and does not claim Bennett wrote about dashboards.

## Core argument

Bennett argues against the modern habit of dividing the world into passive matter ("it,
things") and vibrant life ("us, beings"). Matter, she argues, is lively: things have
trajectories, propensities and effects of their own. She calls this **vital materialism** and
uses it to rethink agency, assemblages and political ecology.

Key terms, with the passages the skill relies on:

- **Thing-power** — "the curious ability of inanimate things to animate, to act, to produce
  effects dramatic and subtle" (p.6); "an efficacy of objects in excess of the human meanings,
  designs, or purposes they express or serve" (p.20).
- **Actant** — a source of action that can be human or nonhuman (Preface, p.viii); "neither an
  object nor a subject but an 'intervener'" (p.9).
- **Distributive agency** — agency is spread across a heterogeneous field rather than located
  in a sovereign subject; a theory of distributive agency "does not posit a subject as the root
  cause of an effect" (p.31). "An actant never really acts alone. Its efficacy or agency always
  depends on the collaboration, cooperation, or interactive interference of many bodies and
  forces" (p.21).
- **Assemblage** — a heterogeneous grouping whose effects are emergent: "Assemblages are not
  governed by any central head" (p.24); "An assemblage owes its agentic capacity to the
  vitality of the materialities that constitute it" (p.34).
- **Political ecology** — acknowledging "nonhuman materialities as participants in a political
  ecology" (p.108), with different types and degrees of power rather than flat equality.

## Chapter map

1. **The Force of Things (pp.1–19)** — the critique of passive matter; the gutter assemblage
   (glove, pollen, rat, bottle cap, stick) as a scene where thing-power becomes noticeable;
   vital materialism and its philosophical lineage.
2. **The Agency of Assemblages (pp.20–38)** — distributive agency, the 2003 North American
   blackout as an agentic assemblage, emergent causality, and the limits of moralized blame.
3. **Edible Matter (pp.39–51)** — food as actant; eating as an assemblage of human and nonhuman
   bodies; consumption, affect and responsibility.
4. **A Life of Metal (pp.52–61)** — inorganic matter as lively; metal's capacities and the
   hylomorphic model's limits.
5. **Neither Vitalism nor Mechanism (pp.62–81)** — vital materialism against both mechanistic
   and vitalist ontologies; Kant, Blumenbach, Driesch, Bergson.
6. **Stem Cells and the Culture of Life (pp.82–93)** — the politics of "life" and the
   ontological ambiguity of stem cells.
7. **Political Ecologies (pp.94–109)** — publics as heterogeneous assemblages; worms, storms
   and other nonhuman participants; a more "vascularized" collective.
8. **Vitality and Self-Interest (pp.110–122)** — the self as itself an assemblage; an expanded,
   ecological notion of self-interest; the book's closing litany.

## What the visualization skill adopted

- **Actants, not inert input.** Schemas, payloads, models, renderers, screens and palettes
  shape what can appear. Schema drift, missingness and platform changes are evidence about the
  assemblage, not noise to be smoothed away.
- **Distributive agency and provenance.** A chart is produced by collectors, codebooks, models,
  databases, libraries, interfaces and researchers. Provenance names the chain and its
  revisions; review decisions belong to it.
- **Emergent assemblage behaviour.** Debug the interaction of loader, data, layout, renderer and
  user, not only the file that looks wrong; small changes can alter the whole reading.
- **Thing-power as excess.** Colour, scale, annotation and layout have material force. Evaluate
  that force, test alternative encodings, and do not use it to smuggle persuasion. This is not a
  claim that data have intentions.
- **Political ecology of data.** Make storage, compute, labour, ownership and exclusion visible
  where they bear on interpretation; keep private infrastructure and credentials out of public
  views.
- **Materiality of the artifact.** Format, resolution, colour space, contrast, font fallback and
  screen are part of the evidence; check rendering and accessibility before interpreting a
  difference.
- **Horizontal attention without flattening power.** Persons, platforms, documents and models
  do not have equal capacities (p.108); "distributed agency" does not dissolve accountability
  for design, privacy or review.

## What was not adopted

- **The ontology as an empirical claim.** Vital materialism is a philosophical position, not a
  finding about AI26/FI27 data or a justification for animistic language in reports.
- **A general theory of politics.** The book's examples (blackouts, food, stem cells, worms) are
  illustrations of the argument, not templates for this project's cases.
- **Any substitution for visualization methods.** Encoding, comparison, uncertainty and
  storytelling rules still come from the visualization literature (Beecham 2025 and the works
  cited there); Bennett changes the attention, not the chart grammar.

## Consequences for this repository

- Provenance panels should name the pipeline and interface versions, not just the data source.
- Network and dashboard debugging should inspect the whole loader–data–renderer–user
  assemblage, and record what changed when a view changed.
- Exported figures need the material details (format, palette, rendering target) alongside the
  reproducibility block.
- Public views must not expose private infrastructure, credentials or researcher-only graph
  context; the political ecology is part of the interpretation, not a public data dump.
- Review notes should distinguish human judgement from model output and from the interface's
  own salience effects.

## Limits

Bennett's argument is normative and ontological; it does not supply empirical methods,
measurement or design rules. The translation into visualization practice is this project's
interpretation, and should be labelled as such in any public writing. Citations are in
[`skills/laclaugpt-data-visualization/REFERENCES.md`](../skills/laclaugpt-data-visualization/REFERENCES.md).
