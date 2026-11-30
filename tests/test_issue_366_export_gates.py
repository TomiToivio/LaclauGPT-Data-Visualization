"""The two export gates that were still missing from the Jeeves handover (issue #366).

B4 — the exporter and the dashboard name the same database through two different variable
families. Accepting both is right; accepting two *disagreeing* values is how a bundle gets built
from a different store than the one that was approved. That now fails closed.

S7 — `prune_private` reduces a payload, but reduction is only half a guarantee: nothing proved that
nothing survived. The audit walks the finished payload at every depth and refuses the whole export
if a private key appears anywhere, including under keys nobody anticipated.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _exporter():
    path = ROOT / "scripts" / "export_ai26_demo_bundle.py"
    spec = importlib.util.spec_from_file_location("demo_exporter", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["demo_exporter"] = module
    spec.loader.exec_module(module)
    return module


exporter = _exporter()


def test_matching_variable_families_are_accepted(monkeypatch) -> None:
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://example.invalid:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://example.invalid:27017")
    monkeypatch.setenv("LACLAUGPT_MONGODB_DATABASE", "ai26db")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "ai26db")
    assert exporter._mongo_target_from_env() == ("mongodb://example.invalid:27017", "ai26db")


def test_one_variable_family_alone_is_accepted(monkeypatch) -> None:
    monkeypatch.delenv("LACLAUGPT_MONGODB_URI", raising=False)
    monkeypatch.delenv("LACLAUGPT_MONGODB_DATABASE", raising=False)
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://example.invalid:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "ai26db")
    assert exporter._mongo_target_from_env() == ("mongodb://example.invalid:27017", "ai26db")


def test_disagreeing_uris_fail_closed(monkeypatch) -> None:
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://primary.invalid:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://other.invalid:27017")
    monkeypatch.setenv("LACLAUGPT_MONGODB_DATABASE", "ai26db")
    try:
        exporter._mongo_target_from_env()
    except ValueError as exc:
        assert "conflicting" in str(exc) or "incomplete" in str(exc)
    else:  # pragma: no cover - the gate exists precisely to stop this
        raise AssertionError("two different stores were accepted")


def test_disagreeing_databases_fail_closed(monkeypatch) -> None:
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://example.invalid:27017")
    monkeypatch.delenv("LACLAUGPT_VIS_MONGODB_URI", raising=False)
    monkeypatch.setenv("LACLAUGPT_MONGODB_DATABASE", "ai26db")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "otherdb")
    try:
        exporter._mongo_target_from_env()
    except ValueError as exc:
        assert "conflicting" in str(exc) or "incomplete" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("two different databases were accepted")


def test_a_nested_review_status_is_caught_at_any_depth() -> None:
    payload = {
        "source_url": "https://example.invalid/a",
        "analysis": {
            "affects": [{"label": "fear", "review_status": "approved"}],
            "levels": {"deeper": {"analysis": {"rows": [{"evidence_ids": ["ev:1"]}]}}},
        },
    }
    problems = exporter.collect_public_violations(payload)
    assert any("review_status" in problem for problem in problems)
    assert any("evidence_ids" in problem for problem in problems)


def test_a_clean_payload_passes() -> None:
    payload = {
        "source_url": "https://example.invalid/a",
        "source": {"platform": "rss", "arena": "elites"},
        "content": {"title": "t", "text": "body"},
        "analysis": {"summary": "s", "entities": [{"label": "actor", "confidence": 0.4}]},
    }
    assert exporter.collect_public_violations(payload) == []


def test_prose_containing_ev_is_not_a_private_identifier() -> None:
    row = {
        "schema_version": "1.0.0",
        "source_url": "https://example.invalid/a",
        "project_id": "ai26",
        "source": {},
        "content": {"text": "However: the evidence is clear; approve: yes; EV:n.gm.Event."},
        "analysis": {},
    }
    exporter.audit_public_record(row)


def test_the_audit_covers_graph_payloads_too() -> None:
    graph = {
        "schema_version": "1.0.0",
        "project_id": "ai26",
        "nodes": [{"id": "n1", "label": "actor", "provenance": {"provenance_id": "p1"}}],
        "edges": [],
    }
    problems = exporter.collect_public_violations(graph)
    assert any("provenance" in problem for problem in problems)


def test_a_foreign_project_id_is_refused() -> None:
    payload = {"source_url": "https://example.invalid/a", "project_id": "ep24"}
    problems = exporter.collect_public_violations(payload)
    assert any("project" in problem.lower() for problem in problems)
