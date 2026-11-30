"""The receiving public host must reject a bundle even if an attacker rehashes its manifest."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "scripts" / "export_ai26_demo_bundle.py"
AUDITOR = ROOT / "scripts" / "audit_ai26_demo_snapshot.py"
UPDATER = ROOT / "scripts" / "update_ai26_demo_release.sh"


def _bundle(tmp_path: Path) -> Path:
    directory = tmp_path / "snapshot"
    subprocess.run(
        [sys.executable, str(EXPORTER), "--synthetic", "--output", str(directory)],
        check=True, capture_output=True, text=True,
    )
    return directory


def _audit(directory: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(AUDITOR), "--bundle", str(directory)],
        check=False, capture_output=True, text=True,
    )


def _change_row_and_rehash(directory: Path, update) -> None:
    records = directory / "records.jsonl"
    rows = [json.loads(line) for line in records.read_text(encoding="utf-8").splitlines()]
    update(rows[0])
    records.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\\n" for row in rows),
        encoding="utf-8",
    )
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"]["records.jsonl"] = hashlib.sha256(records.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def test_a_valid_synthetic_bundle_passes_receiving_side_audit(tmp_path: Path) -> None:
    result = _audit(_bundle(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "3 AI26-only records" in result.stdout


def test_rehashed_nested_review_leak_is_refused(tmp_path: Path) -> None:
    directory = _bundle(tmp_path)
    _change_row_and_rehash(
        directory,
        lambda row: row["analysis"].update({"affects": [{"label": "x", "review_status": "private"}]}),
    )
    result = _audit(directory)
    assert result.returncode != 0
    assert "rejected" in result.stderr


def test_rehashed_ep24_row_is_refused(tmp_path: Path) -> None:
    directory = _bundle(tmp_path)
    _change_row_and_rehash(directory, lambda row: row.update({"project_id": "ep24"}))
    assert _audit(directory).returncode != 0


def test_public_updater_invokes_received_snapshot_audit() -> None:
    source = UPDATER.read_text(encoding="utf-8")
    assert "audit_ai26_demo_snapshot.py" in source
    assert source.index("audit_ai26_demo_snapshot.py") < source.index("# 2. Stage the release")
