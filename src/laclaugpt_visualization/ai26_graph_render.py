"""Offline D3 renderer for the AI26 bounded graph view."""
from __future__ import annotations

import json
from importlib.resources import files
from typing import Any


def graph_html(graph: dict[str, Any], *, public_demo: bool = False) -> str:
    """Embed the local pinned D3 bundle. Never load an external script with research data."""
    assets = files("laclaugpt_visualization").joinpath("ai26_graph_assets")
    template = assets.joinpath("force_graph.html").read_text(encoding="utf-8")
    bundle = assets.joinpath("d3.v5.min.js").read_text(encoding="utf-8")
    if public_demo:
        # Only presentation fields cross the browser boundary; local IDs preserve graph topology.
        ids = {node["id"]: str(i) for i, node in enumerate(graph["nodes"])}
        graph = {
            "nodes": [
                {**{k: node[k] for k in ("label", "kind", "layers", "degree")}, "id": ids[node["id"]]}
                for node in graph["nodes"]
            ],
            "edges": [
                {
                    **{k: edge[k] for k in (
                        "layer", "type", "directed", "assertion_kind", "stance", "weight",
                        "timestamp", "source_url",
                    ) if k in edge},
                    "source": ids[edge["source"]], "target": ids[edge["target"]],
                }
                for edge in graph["edges"]
            ],
        }
    payload = json.dumps(graph, ensure_ascii=True, default=str).replace("<", "\\u003c")
    # Escaping '<' protects the enclosing script from producer-controlled labels/URLs.
    return template.replace("/* D3_BUNDLE */", bundle).replace("/* GRAPH_DATA */", payload)
