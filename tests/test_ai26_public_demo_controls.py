"""Regression checks for the shared AI26 dashboard's public graph controls."""
import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src/laclaugpt_visualization/ai26_dashboard.py"


def test_ai26_dashboard_has_no_file_upload_widget():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    assert not any(
        isinstance(node, ast.Attribute) and node.attr == "file_uploader"
        for node in ast.walk(tree)
    )


def test_demo_network_renderer_disables_private_graph_controls():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    demo = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run_demo")
    calls = [
        node for node in ast.walk(demo)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_networks"
    ]
    assert calls
    assert all(
        any(k.arg == "public_demo" and isinstance(k.value, ast.Constant) and k.value.value is True
            for k in call.keywords)
        for call in calls
    )


def test_public_graph_payload_drops_internal_ids_and_provenance():
    from laclaugpt_visualization.ai26_graph_render import graph_html

    node = {"id": "private-node", "label": "Public label", "kind": "actor",
            "layers": ["da"], "degree": 1, "provenance": "private-node-provenance"}
    edge = {"source": "private-node", "target": "private-node",
            "layer": "da", "type": "relation", "review_status": "private-review",
            "provenance": {"evidence_ids": ["private-evidence"]}}
    rendered = graph_html({"nodes": [node], "edges": [edge]}, public_demo=True)
    assert "Public label" in rendered
    assert "private-node" not in rendered
    assert "private-review" not in rendered
    assert "private-evidence" not in rendered
