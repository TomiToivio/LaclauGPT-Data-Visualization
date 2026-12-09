"""What a visitor arriving at the public demo is actually looking at (#244).

The demo page is reachable from the methods site, from the repository README and from a link someone
pasted into a chat. A visitor who lands there without that context sees charts about AI discourse in
Finland and has no way to tell what the project is, which slice of it the charts cover, or where the
method is documented. The provenance panel answers *which export*; this module answers *what is this*.

Two constraints shape the copy. It states the dataset scope from the bundle's own manifest, never from
the project plan, so the page cannot promise coverage the bundle does not have. And it says what the
demo does **not** contain — no EP24, no row-level research data — because the boundary is the thing a
reader is most likely to get wrong.
"""

from __future__ import annotations

from laclaugpt_visualization.demo_provenance import BundleProvenance

#: Where the method, the repository roles and the code live.
METHODS_SITE = "https://tomitoivio.github.io/LaclauGPT/"
SOURCE_REPOSITORY = "https://github.com/TomiToivio/LaclauGPT"
PUBLICATION_POLICY = (
    "https://github.com/TomiToivio/LaclauGPT/blob/main/docs/DATA_PUBLICATION_POLICY.md"
)

DESCRIPTION = (
    "LaclauGPT is an open-source **AC/DT** (Anarcho-Computational/Discourse-Theoretical) pipeline for "
    "collecting, analysing and visualising research data, created by Tomi Toivio in HEPP at the University "
    "of Helsinki for the 2024 European Parliament election study and developed since then as reusable "
    "Collection, Analysis and Visualization modules. AC/DT treats method as an interpretive practice: a "
    "curated-feed observation, an LLM annotation and a researcher's interpretation each have a different "
    "evidential status, and the record keeps them apart. Every label you see here is a provisional, "
    "evidence-linked interpretation for human review — not a finding, and not an actor's own identity."
)

BOUNDARY = (
    "**What this demo is not.** It serves AI26 only: EP24 is refused rather than filtered, and no other "
    "study enters the bundle. It carries an explicit field allowlist — no raw payloads, no media "
    "references, no native ids, no review state and no row-level research data. It is not a dataset "
    "release, and publishing it does not authorise an AI26 dataset deposit."
)


def scope_line(provenance: BundleProvenance) -> str:
    """The dataset scope the bundle records about itself, in one sentence.

    The manifest is the only authority here. A bundle that cannot say what it covers is reported as
    unverified rather than described from the project plan.
    """
    if not provenance.manifest_present:
        return (
            "The bundle does not record its own scope (no readable manifest), so the coverage of the "
            "figures below is unverified. Treat the page as a technical demonstration of the views."
        )
    parts: list[str] = []
    if provenance.records is not None:
        parts.append(f"{provenance.records:,} records".replace(",", " "))
    if provenance.platforms:
        parts.append("platforms " + ", ".join(provenance.platforms))
    elif provenance.platforms_requested:
        parts.append("platforms requested " + ", ".join(provenance.platforms_requested))
    if provenance.dropped_records:
        parts.append(f"{provenance.dropped_records:,} records dropped at export".replace(",", " "))
    if not parts:
        return (
            "The bundle's manifest is readable but records no count, platforms or scope, so the coverage "
            "of the figures below is unverified."
        )
    scope = "; ".join(parts) + "."
    if provenance.is_test_artifact:
        scope += " The manifest marks this bundle as a bounded or synthetic test artifact, not the publication scope."
    return scope


def about_markdown(provenance: BundleProvenance) -> str:
    """The whole 'about this demo' block, as Markdown for one Streamlit expander."""
    return "\n\n".join(
        [
            DESCRIPTION,
            "**Dataset scope.** " + scope_line(provenance),
            BOUNDARY,
            "**Method and code.** [Research site and documentation]("
            + METHODS_SITE
            + ") · [Source repository]("
            + SOURCE_REPOSITORY
            + ") · [Data publication policy]("
            + PUBLICATION_POLICY
            + ")",
        ]
    )


def render_demo_about(st, provenance: BundleProvenance) -> None:
    """Render the block. Closed by default: the page leads with the data, not with prose."""
    with st.expander("About this demo — what it is and what it contains", expanded=False):
        st.markdown(about_markdown(provenance), unsafe_allow_html=False)
