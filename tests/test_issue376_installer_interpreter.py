"""The installer must verify with an interpreter the operator names (#376).

Found while preparing the Jeeves handover: on a host whose `python3` is older than the release runtime,
the updater ran its *verification* step with that interpreter and died on an import
(`from datetime import UTC`) **before** it could say anything about the bundle. The failure looks like a
corrupt artefact and is really a PATH accident — the worst kind of false negative for an operator who is
about to promote a public copy at 03:00.

`--python` (or `PYTHON_BIN`) makes the choice explicit. These tests pin the flag, and pin the rule that
matters more: the script must not fall back to a bare `python3` anywhere, or the same accident returns
in one forgotten call site.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / "scripts" / "update_ai26_demo_release.sh"
EXPORTER = ROOT / "scripts" / "export_ai26_demo_bundle.py"


@pytest.fixture
def synthetic_bundle(tmp_path: Path) -> Path:
    bundle = tmp_path / "bundle"
    result = subprocess.run(
        [sys.executable, str(EXPORTER), "--synthetic", "--out", str(bundle)],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return bundle


def _manifest_sha(bundle: Path) -> str:
    import hashlib

    return hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest()


def test_dry_run_uses_the_interpreter_it_is_given(synthetic_bundle: Path, tmp_path: Path) -> None:
    result = subprocess.run(
        [
            "bash",
            str(UPDATER),
            "--bundle",
            str(synthetic_bundle),
            "--root",
            str(tmp_path / "root"),
            "--manifest-sha256",
            _manifest_sha(synthetic_bundle),
            "--python",
            sys.executable,
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "verified" in result.stdout
    assert "dry run: would write" in result.stdout


def test_the_flag_is_documented(synthetic_bundle: Path) -> None:
    result = subprocess.run(
        ["bash", str(UPDATER), "--help"], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0
    assert "--python CMD" in result.stdout


def test_no_bare_python3_call_remains() -> None:
    """One forgotten call site reintroduces the PATH accident, so the rule is asserted, not trusted."""
    script = UPDATER.read_text(encoding="utf-8")
    offenders = [
        line.strip()
        for line in script.splitlines()
        if re.search(r"(^|[\s\"'(])python3\s", line) and "PYTHON_BIN" not in line
    ]

    assert not offenders, f"installer calls a bare python3: {offenders[:3]}"
