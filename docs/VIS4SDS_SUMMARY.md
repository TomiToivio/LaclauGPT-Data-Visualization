# Summary — *Visualization for Social Data Science* (Beecham 2025)

Source: Roger Beecham, *Visualization for Social Data Science* (Boca Raton, FL: Chapman &
Hall/CRC, 2025), online edition <https://vis4sds.github.io/vis4sds/>, consulted 2026-12-07.
This note records what the Visualization skill adopted and what it deliberately left out.

## What the book is

A methods book for social scientists who need to visualise data, not a gallery of chart
types. Each chapter pairs **concepts** (why a graphic works, which comparison it supports)
with **techniques** (reproducible code in R, Quarto and ggplot2) on real social-science
data. It follows Donoho's six facets of data science — gathering and exploration,
representation, computing, visualization, modelling, and reflection on the discipline — and
treats visualization as part of analysis, not a final decoration.

## Chapter map

1. **Introduction** — why visualization belongs in data science; what kind of visualization
   to make; design and analysis as a deliberate process; reproducible workflows.
2. **Data fundamentals** — data frames, variable and observation types, tidy data, import
   and manipulation. The point for us: a graphic is only as honest as the grain and type
   decisions behind it.
3. **Visualization fundamentals** — characteristics of effective graphics, the grammar of
   graphics, marks and visual channels, empirical evaluation of encodings (Cleveland &
   McGill; Heer & Bostock), symbolisation and colour.
4. **Exploratory data analysis** — statistical graphics for continuous and categorical
   variables; within- and between-variable variation; standardised bars and mosaic plots;
   encoding variation from expectation; comparison through juxtaposition, superposition and
   explicit encoding.
5. **Geographic networks** — node summaries, node-link diagrams, origin–destination
   matrices and OD maps. Node-link layouts expose topology but give long/high-volume edges
   disproportionate salience; matrices give every pair equal graphic saliency.
6. **Models** — quantifying variation and co-variation, modelling, evaluating model bias
   (including spatial residual structure), grouped/geographic effects, estimate volatility
   and alternative specifications; lineups for model evaluation.
7. **Uncertainty** — visual variables for uncertainty; frequency framing; quantifying and
   visualising uncertainty in frequencies; problems with hard error bars; half-eye/gradient
   intervals; multiple comparisons and shrinkage.
8. **Visual storytelling** — designed, partial, intuitive, compelling and situated stories;
   annotation and saliency; the political dimension of framing; composition of a data story.

## What the skill adopted

- **Question-first design**: start from the comparison or decision, not from a chart type.
- **Encoding hierarchy**: position on a common scale first, then length, angle/slope,
  area/volume, colour value; colour hue only for nominal categories.
- **Comparison strategies**: small multiples/facets, superposition on a shared space, and
  explicit difference/ratio encodings.
- **EDA before modelling**: distributions and covariation first; denominators and variation
  from expectation rather than naked rankings.
- **Networks**: pair node-link views with matrices/ordered heatmaps; state layout, filters
  and edge meaning; do not read substantive proximity into force-directed positions.
- **Models**: uncertainty and residual/group bias, alternative specifications, no causal
  language from observational associations.
- **Uncertainty**: frequency framing, gradient/half-eye intervals instead of hard error
  bars, shrinkage for multiple comparisons, explicit interval level and sample size.
- **Storytelling**: designed and partial, ordered, annotated, limitations visible; separate
  explanation from persuasion in public communication.
- **Reproducibility**: record data version, filters, transformations, scales and code
  revision behind exported figures.

## What was not adopted

- **R/Quarto/ggplot2 mechanics** — this repository is Python/Streamlit/D3. The principles
  are stack-neutral; the code is not copied.
- **UK-specific datasets and case studies** (STATS19, London commuting, British Election
  Study) — useful as examples, not as project data or evidence about AI26/FI27.
- **Book-specific figure choices** — the skill states default principles and asks the agent
  to justify deviations, rather than mandating one chart for every task.

## Consequences for this repository

- AI26/FI27 comparative views should default to small multiples by study/arena/time window,
  with visible sample sizes, instead of a single crowded overlay.
- Network pages should offer a matrix or ordered heatmap alongside the node-link view, and
  label edges as observed relations only.
- Uncertainty, abstention, multi-label overlap and missing data must remain visible; a
  polished chart must not imply precision the analysis does not have.
- Exported figures need a reproducibility block (snapshot, filters, code revision), matching
  the repository's provenance rules.
- Public-facing views must not use annotation or saliency to imply causal or ideological
  conclusions beyond the evidence.

## Limits

The book is a 2025 methods text with UK-centred examples. It offers design and analysis
principles, not evidence about LaclauGPT data, Finnish politics or AI discourse. Citations
are in [`skills/laclaugpt-data-visualization/REFERENCES.md`](../skills/laclaugpt-data-visualization/REFERENCES.md).
