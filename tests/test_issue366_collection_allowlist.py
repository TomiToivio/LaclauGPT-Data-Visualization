"""The public bundle may read only AI26 collections, and only the ones named (#366, B1).

The research database holds `ep2024`, `ep24_dataframe`, `brazil26__records`, the EP24 reprocess
tables and a long list of HEPP collections next to the AI26 ones. The exporter used to reach into
collections by literal name at every call site, so one typo or one well-meant edit would have
exported a different project's rows into a public bundle. These tests pin the allowlist, prove the
resolver refuses everything else, and — the part that keeps holding after this commit — scan the
exporter's own source so a new bare `db["..."]` subscript fails the suite.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_ai26_demo_bundle.py"
_spec = importlib.util.spec_from_file_location("export_ai26_demo_bundle", _SCRIPT)
assert _spec and _spec.loader
exporter = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = exporter
_spec.loader.exec_module(exporter)

#: Collections that exist in the same database and must never be reachable from a public bundle.
FOREIGN = [
    "ep2024",
    "ep24_dataframe",
    "brazil26__records",
    "hepp_hungary2026_facebook",
    "laclaugpt_ep2024_reprocess_finland_analysis",
    "kg_nodes_v2",
    "ai26__records_archive",
]


class _FakeDB:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def __getitem__(self, name: str):
        self.asked.append(name)
        return {"name": name}


def test_the_allowlist_is_exactly_the_three_public_sources_and_their_graph() -> None:
    assert set(exporter.AI26_COLLECTIONS.values()) == {
        "kg_meta",
        "kg_nodes",
        "kg_edges",
        "ai26__records",
        "ai26__analysis_results",
    }


def test_every_role_resolves_to_a_real_handle() -> None:
    db = _FakeDB()
    for role in exporter.AI26_COLLECTIONS:
        assert exporter.collection(db, role)["name"] == exporter.AI26_COLLECTIONS[role]
    assert db.asked == list(exporter.AI26_COLLECTIONS.values())


@pytest.mark.parametrize("name", FOREIGN)
def test_a_foreign_collection_is_refused_even_when_asked_for_explicitly(name: str) -> None:
    with pytest.raises(SystemExit, match="not an AI26 collection"):
        exporter.collection(_FakeDB(), "records", override=name)


def test_an_unknown_role_is_refused() -> None:
    with pytest.raises(SystemExit, match="unknown collection role"):
        exporter.collection(_FakeDB(), "everything")


def _subscripted_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            value = node.value
            if isinstance(value, ast.Name) and value.id == "db":
                index = node.slice
                if isinstance(index, ast.Constant) and isinstance(index.value, str):
                    names.add(index.value)
    return names


def test_the_exporter_source_has_no_bare_collection_subscripts() -> None:
    """A new `db["x"]` would bypass the allowlist; the suite says so instead of a reviewer."""
    tree = ast.parse(_SCRIPT.read_text(encoding="utf-8"))
    bare = _subscripted_names(tree)
    assert bare == set(), f"use collection(db, role) instead of db[...]: {sorted(bare)}"


def test_collection_names_are_confined_to_the_allowlist_and_the_operator_scope() -> None:
    """A name may appear in the allowlist and in the env-declared scope, nowhere else.

    `validate_export_scope()` asks the operator to declare `AI26_EXPORT_COLLECTIONS` explicitly, so
    the two record collections are legitimately written twice. Any third mention is a copy of the
    truth that will drift away from it.
    """
    source = _SCRIPT.read_text(encoding="utf-8")
    for name in ("kg_meta", "kg_nodes", "kg_edges", "ai26__records", "ai26__analysis_results"):
        assert name in exporter.AI26_COLLECTIONS.values(), f"{name} is not in the allowlist"
        assert source.count(f'"{name}"') <= 2, f"{name} is named more than twice"
