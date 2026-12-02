"""Display explicit upstream relations, with bounded graph previews and private-only exports."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from laclaugpt_visualization.ai26_database import _mongo_client
from laclaugpt_visualization.config import Settings


def _networks(
    frame: pd.DataFrame,
    settings: Settings | None = None,
    *,
    artifact_path: Path | None = None,
    public_demo: bool = False,
) -> None:
    from streamlit.components.v1 import html

    from laclaugpt_visualization.ai26_graph_render import graph_html
    from laclaugpt_visualization.ai26_networks import (
        LAYERS,
        graph_view,
        load_mongo_artifact,
    )

    st.markdown("### Discourse and social networks")
    st.caption(
        "DA: coded relations · DNA: experimental coded statements · SNA: experimental "
        "social ties. Shared producer IDs connect layers, never similar names. Dashed edges "
        "indicate coded/inferred assertions; layout and visible degree are descriptive."
    )
    artifact = None
    if artifact_path is not None:
        # Issue #342: a copied demo ships a versioned graph bundle and never reaches a database.
        try:
            artifact = json.loads(Path(artifact_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            st.warning(
                f"Bundled graph artifact unreadable ({type(artifact_path).__name__}); "
                "showing explicit DA relations only."
            )
            artifact = None
    if settings is not None and not frame.empty:
        client = None
        try:
            client = _mongo_client(settings)
            artifact = load_mongo_artifact(
                client[settings.mongodb_database],
                set(frame["source_url"].astype(str)),
            )
        except Exception as exc:  # noqa: BLE001 -- optional upstream graph must not disable DA
            st.warning(f"Upstream graph unavailable: {type(exc).__name__}.")
        finally:
            if client is not None:
                client.close()
    if artifact is None:
        st.info(
            "No validated upstream graph available. Showing explicit DA relations only; no DNA/SNA inferred."
        )
    try:
        baseline = graph_view(frame, artifact)
    except (ValueError, TypeError) as exc:
        st.warning(f"Upstream graph rejected: {exc}")
        artifact = None
        baseline = graph_view(frame)
    left, right, third = st.columns(3)
    for col, layer in zip((left, right, third), LAYERS, strict=True):
        col.metric(f"{layer.upper()} available edges", baseline["availability"][layer])
    chosen = st.multiselect(
        "Network layers", list(LAYERS), default=list(LAYERS), format_func=str.upper
    )
    types = sorted({edge["type"] for edge in baseline["edges"] if edge.get("type")})
    edge_types = st.multiselect("Relation types (visible preview)", types)
    a, b, c = st.columns(3)
    nodes = a.number_input("Node limit", 10, 500, 250, 10)
    edges = b.number_input("Edge limit", 10, 1000, 500, 10)
    weight = c.number_input("Minimum reported edge weight", min_value=0.0, value=0.0)
    graph = graph_view(
        frame,
        artifact,
        layers=tuple(chosen),
        max_nodes=int(nodes),
        max_edges=int(edges),
        min_weight=float(weight),
        edge_types=tuple(edge_types),
    )
    st.caption(
        f"{len(graph['nodes'])} nodes · {len(graph['edges'])} displayed edges / "
        f"{graph['matched_edges']} matching in the loaded source window."
    )
    if graph["truncated"] or graph["input_truncated"]:
        st.warning("Graph is bounded/truncated; not the full network. Narrow the source filters.")
    if graph["omitted_unlinked_edges"]:
        st.caption(
            f"{graph['omitted_unlinked_edges']} upstream edges lack usable source/endpoint links."
        )
    if not graph["edges"]:
        st.info("No explicit relations match this combination of filters.")
    else:
        html(graph_html(graph, public_demo=public_demo), height=730, scrolling=True)
        if not public_demo:
            st.download_button(
                "Download visible graph JSON",
                json.dumps(graph, ensure_ascii=False, default=str),
                "ai26-network.json",
                "application/json",
            )
            with st.expander("Evidence-bearing relations"):
                ids = {node["id"]: node["label"] for node in graph["nodes"]}
                evidence = pd.DataFrame(
                    [
                        {
                            "From": ids[edge["source"]],
                            "To": ids[edge["target"]],
                            "Layer": edge["layer"].upper(),
                            "Relation": edge["type"],
                            "Review": edge.get("review_status"),
                            "Stance": edge.get("stance"),
                            "Source": edge["source_url"],
                            "Evidence": ", ".join(
                                map(str, edge["provenance"].get("evidence_ids") or [])
                            ),
                        }
                        for edge in graph["edges"]
                    ]
                )
                st.dataframe(evidence, width="stretch", hide_index=True)
