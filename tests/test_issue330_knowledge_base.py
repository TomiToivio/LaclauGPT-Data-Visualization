"""Knowledge-base dashboard surface (#330) on synthetic fixtures.

The page itself is Streamlit; these tests hold the pure functions that decide
what the page shows: root discovery, guide loading, ledger parsing, checksum
verification and revision display. No private data, no network.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from laclaugpt_visualization.knowledge_base import (
    ChecksumReport,
    checksum_report,
    file_stamp,
    load_guide,
    load_ledger,
    parse_ledger,
    resolve_kb_root,
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "private"
    _write(root / "knowledge_base" / "README.md", "# KB guide\n\nTwo-phase flow.\n")
    _write(
        root / "knowledge_base" / "CHANGE_LEDGER.md",
        "# Ledger\n\n"
        "## 2026-12-14T07:35:00Z — batch KB-2026-12-14-01\n\n"
        "**Status:** proposed → approved → deployed\n\n---\n\n"
        "## 2026-12-21T16:00:00Z — batch KB-2026-12-21-01\n\n"
        "**Status:** deployed\n",
    )
    guide = (root / "knowledge_base" / "README.md").read_bytes()
    ledger = (root / "knowledge_base" / "CHANGE_LEDGER.md").read_bytes()
    manifest = (
        f"{hashlib.sha256(guide).hexdigest()}  knowledge_base/README.md\n"
        f"{hashlib.sha256(ledger).hexdigest()}  knowledge_base/CHANGE_LEDGER.md\n"
    )
    _write(root / "knowledge_base" / "files.sha256", manifest)
    return root


def test_env_root_wins_when_it_contains_the_knowledge_base(tmp_path):
    root = _repo(tmp_path)
    assert resolve_kb_root({"LACLAUGPT_PRIVATE_ROOT": str(root)}, fallbacks=()) == root
    assert resolve_kb_root({"LACLAUGPT_KB_ROOT": str(tmp_path)}, fallbacks=()) is None  # no knowledge_base/


def test_guide_prefers_the_canonical_file(tmp_path):
    root = _repo(tmp_path)
    text, source = load_guide(root)
    assert "Two-phase flow" in text
    assert source == root / "knowledge_base" / "README.md"


def test_guide_falls_back_to_the_pointer_page(tmp_path):
    root = tmp_path / "repo"
    _write(root / "docs" / "knowledge" / "RESEARCHER_GUIDE.md", "# moved\n")
    text, source = load_guide(root)
    assert text.startswith("# moved")
    assert source.relative_to(root).as_posix() == "docs/knowledge/RESEARCHER_GUIDE.md"
    assert load_guide(tmp_path / "empty") is None


def test_ledger_parses_batches_newest_first_with_status():
    text = (
        "## 2026-12-14T07:35:00Z — batch KB-01\n\n**Status:** proposed → deployed\n\n"
        "## 2026-12-21T16:00:00Z — batch KB-02\n\n**Status:** deployed\n"
    )
    entries = parse_ledger(text)
    assert [entry.title for entry in entries] == ["batch KB-02", "batch KB-01"]
    assert entries[0].stamp.startswith("2026-12-21")
    assert "deployed" in entries[0].status


def test_ledger_entries_are_searchable_by_title_and_status(tmp_path):
    root = _repo(tmp_path)
    entries = load_ledger(root)
    assert [entry.stamp[:10] for entry in entries] == ["2026-12-21", "2026-12-14"]
    assert entries[0].matches("kb-2026-12-21")
    assert entries[0].matches("DEPLOYED")
    assert not entries[1].matches("no-such-batch")


def test_checksums_pass_on_an_untouched_tree(tmp_path):
    report = checksum_report(_repo(tmp_path))
    assert report.checked == 2
    assert report.ok is True
    assert "match" in report.summary


def test_checksums_flag_a_changed_and_a_missing_file(tmp_path):
    root = _repo(tmp_path)
    (root / "knowledge_base" / "README.md").write_text("edited without ledger\n", encoding="utf-8")
    (root / "knowledge_base" / "CHANGE_LEDGER.md").unlink()
    report = checksum_report(root)
    assert report.ok is False
    assert report.mismatched == ("knowledge_base/README.md",)
    assert report.missing == ("knowledge_base/CHANGE_LEDGER.md",)


def test_missing_manifest_is_reported_not_faked(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    report = checksum_report(root)
    assert report == ChecksumReport(checked=0, ok=False)
    assert "no checksum manifest" in report.summary


def test_file_stamp_reports_missing_instead_of_raising(tmp_path):
    root = _repo(tmp_path)
    assert file_stamp(root, "knowledge_base/README.md").endswith("Z")
    assert file_stamp(root, "knowledge_base/nope.md") == "missing"
