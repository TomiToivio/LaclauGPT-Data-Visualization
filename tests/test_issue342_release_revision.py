"""A copy must be able to say which build it is running (#342).

In the clean-room rehearsal of the handover, the dashboard rendered "Release revision unavailable" — correct
code (no `.git`, no operator-set variable) and useless evidence: the one question a recipient asks about a
copy is which commit produced it. The release archive now carries `RELEASE.json`, and the dashboard falls back
to it, then to the bundle's own `code_revision`.
"""

from __future__ import annotations

import json

import pytest

from laclaugpt_visualization import ai26_research_ux

COMMIT = "ac18248678c092ae949711644dd0e7ad6aef0c6b"


@pytest.fixture(autouse=True)
def clear_cache():
    ai26_research_ux.release_revision.cache_clear()
    yield
    ai26_research_ux.release_revision.cache_clear()


def test_an_operator_declared_revision_still_wins(monkeypatch):
    monkeypatch.setenv("LACLAUGPT_VIS_RELEASE_SHA", "abcdef1")

    assert ai26_research_ux.release_revision() == ("abcdef1", "Deployment revision")


def test_a_release_archive_reports_the_commit_it_was_built_from(monkeypatch, tmp_path):
    monkeypatch.delenv("LACLAUGPT_VIS_RELEASE_SHA", raising=False)
    release = tmp_path / "RELEASE.json"
    release.write_text(json.dumps({"source_commit": COMMIT}), encoding="utf-8")
    monkeypatch.setattr(
        ai26_research_ux.Path,
        "resolve",
        lambda self: tmp_path / "src" / "laclaugpt_visualization" / "x.py",
    )

    revision, label = ai26_research_ux.release_revision()

    assert revision == COMMIT
    assert label == "Release revision"


def test_a_bundle_states_its_revision_when_the_release_file_is_absent(monkeypatch, tmp_path):
    monkeypatch.delenv("LACLAUGPT_VIS_RELEASE_SHA", raising=False)
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "records.jsonl").write_text("", encoding="utf-8")
    (bundle / "manifest.json").write_text(
        json.dumps({"code_revision": "deadbee"}), encoding="utf-8"
    )
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_BUNDLE", str(bundle / "records.jsonl"))
    monkeypatch.setattr(
        ai26_research_ux.Path,
        "resolve",
        lambda self: tmp_path / "src" / "laclaugpt_visualization" / "x.py",
    )

    assert ai26_research_ux.release_revision() == ("deadbee", "Bundle revision")


def test_a_path_or_secret_in_a_release_file_is_refused(monkeypatch, tmp_path):
    monkeypatch.delenv("LACLAUGPT_VIS_RELEASE_SHA", raising=False)
    release = tmp_path / "RELEASE.json"
    release.write_text(json.dumps({"source_commit": "/home/someone/checkout"}), encoding="utf-8")
    monkeypatch.setattr(
        ai26_research_ux.Path,
        "resolve",
        lambda self: tmp_path / "src" / "laclaugpt_visualization" / "x.py",
    )

    assert ai26_research_ux.release_revision() == ("", "Release revision unavailable")
