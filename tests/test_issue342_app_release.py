"""The application release a copied AI26 demo installs from (#342).

The data bundle and the installer were already covered. This pins the missing half of the handover: an
application artefact that a recipient can verify, install twice, and roll back — built here from the working
tree, with no access to the development host.

Two things are asserted beyond "the builder runs":

* the archive carries **nothing** it must not — no virtualenv, no tests, no data, no `.env` — because that
  failure would be invisible until the artefact was already in someone else's hands;
* two installations from the same release are genuinely independent: updating one leaves the other serving the
  bundle it had, which is the isolation the issue asks to be demonstrated rather than promised.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
BUILDER = REPO / "scripts" / "build_ai26_demo_app_release.py"
EXPORTER = REPO / "scripts" / "export_ai26_demo_bundle.py"
UPDATER = REPO / "scripts" / "update_ai26_demo_release.sh"

FORBIDDEN_PARTS = (".git/", "/tests/", "/data/", "__pycache__", "/.venv/", ".pytest_cache")


def build(out: Path, version: str = "test-1") -> tuple[Path, dict]:
    result = subprocess.run(
        [sys.executable, str(BUILDER), "--out", str(out), "--version", version],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(result.stdout)
    archive = out / payload["archive"]
    manifest = json.loads((out / payload["manifest"]).read_text(encoding="utf-8"))
    return archive, manifest


def test_the_release_carries_the_application_and_its_documented_install_path(tmp_path):
    archive, manifest = build(tmp_path / "dist")

    with tarfile.open(archive) as contents:
        names = {member.name for member in contents.getmembers() if member.isfile()}

    assert "ai26-demo-app/src/laclaugpt_visualization/ai26_dashboard.py" in names
    assert "ai26-demo-app/scripts/update_ai26_demo_release.sh" in names
    assert "ai26-demo-app/deploy/ai26-demo.env.example" in names
    assert "ai26-demo-app/docs/ai26-demo-handover.md" in names
    assert "ai26-demo-app/requirements-lock.txt" in names
    assert "ai26-demo-app/uv.lock" in names
    assert any("--require-hashes" in step for step in manifest["install"])
    assert manifest["file_count"] == len(manifest["files"]) == len(names)


def test_the_manifest_says_what_a_recipient_needs_to_trust_it(tmp_path):
    _archive, manifest = build(tmp_path / "dist")

    for key in (
        "release_version",
        "source_commit",
        "build_date_utc",
        "built_with_python",
        "supported_platform",
        "dashboard_schema_version",
        "archive",
        "files",
    ):
        assert manifest[key], key
    assert len(manifest["archive"]["sha256"]) == 64
    assert all(len(entry["sha256"]) == 64 for entry in manifest["files"])
    assert manifest["contains_no"]


def test_no_virtualenv_test_data_or_environment_file_travels_with_the_release(tmp_path):
    archive, _manifest = build(tmp_path / "dist")

    with tarfile.open(archive) as contents:
        names = [member.name for member in contents.getmembers() if member.isfile()]

    offenders = [name for name in names if any(part in name for part in FORBIDDEN_PARTS)]
    assert offenders == []
    assert [name for name in names if name.endswith(".env") or "/.env." in name] == []
    assert [name for name in names if "/pages/" in name] == []


def test_two_builds_of_one_commit_list_the_same_files(tmp_path):
    _first, manifest_a = build(tmp_path / "a")
    _second, manifest_b = build(tmp_path / "b")

    assert [entry["path"] for entry in manifest_a["files"]] == [
        entry["path"] for entry in manifest_b["files"]
    ]
    # Reproducible mtimes: the member listing is identical, so a diff between two builds is real.
    with tarfile.open(tmp_path / "a" / manifest_a["archive"]["name"]) as contents:
        assert {member.mtime for member in contents.getmembers()} == {0}


def test_a_tampered_archive_fails_the_check(tmp_path):
    archive, _manifest = build(tmp_path / "dist")
    with archive.open("ab") as handle:
        handle.write(b"tampered")

    result = subprocess.run(
        [sys.executable, str(BUILDER), "--check", str(archive)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "checksum" in result.stdout


def test_a_file_changed_inside_a_rehashed_archive_is_still_caught(tmp_path):
    """The per-member digests are what catch a manifest edited to accept a modified archive."""
    import hashlib
    import io

    archive, manifest = build(tmp_path / "dist")
    rewritten = tmp_path / "dist" / "rewritten.tar.gz"
    with tarfile.open(archive) as source, tarfile.open(rewritten, "w:gz") as target:
        for member in source.getmembers():
            payload = source.extractfile(member).read() if member.isfile() else b""
            if member.name.endswith("README.md"):
                payload = payload + b"\nchanged\n"
                member.size = len(payload)
            target.addfile(member, io.BytesIO(payload))

    name = manifest["archive"]["name"]
    shutil.copy(rewritten, tmp_path / "dist" / name)
    new_sha = hashlib.sha256((tmp_path / "dist" / name).read_bytes()).hexdigest()
    manifest["archive"]["sha256"] = new_sha
    (tmp_path / "dist" / "ai26-demo-app-test-1.manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    (tmp_path / "dist" / f"{name}.sha256").write_text(f"{new_sha}  {name}\n", encoding="utf-8")

    problems = json.loads(
        subprocess.run(
            [sys.executable, str(BUILDER), "--check", str(tmp_path / "dist" / name)],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
    )["problems"]

    assert any("contents do not match" in problem for problem in problems)


def _synthetic_bundle(tmp_path: Path, name: str) -> Path:
    out = tmp_path / name
    subprocess.run(
        [sys.executable, str(EXPORTER), "--synthetic", "--out", str(out)],
        capture_output=True,
        text=True,
        check=True,
    )
    return out


def _stub_systemctl(tmp_path: Path) -> Path:
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    stub = bindir / "systemctl"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    return bindir


def _health_server():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/_stcore/health"


def _install(bundle: Path, root: Path, health_url: str, bindir: Path):
    import hashlib
    import os

    env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"}
    return subprocess.run(
        [
            "bash",
            str(UPDATER),
            "--bundle",
            str(bundle),
            "--root",
            str(root),
            "--manifest-sha256",
            hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest(),
            "--service",
            "ai26-demo-test.service",
            "--health-url",
            health_url,
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@pytest.mark.skipif(shutil.which("bash") is None, reason="the installer is a bash script")
def test_two_copies_install_and_updating_one_leaves_the_other_alone(tmp_path):
    """The isolation the issue asks to be demonstrated: two copies of one release, one update."""
    server, health_url = _health_server()
    bindir = _stub_systemctl(tmp_path)
    first_bundle = _synthetic_bundle(tmp_path, "bundle-a")
    second_bundle = _synthetic_bundle(tmp_path, "bundle-b")
    copy_a = tmp_path / "copy-a"
    copy_b = tmp_path / "copy-b"

    try:
        for root in (copy_a, copy_b):
            result = _install(first_bundle, root, health_url, bindir)
            assert result.returncode == 0, result.stderr
            assert (root / "current").exists()

        original_a = (copy_a / "current").resolve()
        original_b = (copy_b / "current").resolve()
        untouched = (copy_b / "current" / "records.jsonl").read_text(encoding="utf-8")

        # Update one copy only; the other must keep serving exactly the records it had. Compare content, not
        # release stamps: a stamp is a build timestamp, so two builds a second apart differ in it while saying
        # nothing about isolation.
        updated = _install(second_bundle, copy_a, health_url, bindir)
        assert updated.returncode == 0, updated.stderr
        assert (copy_a / "current").resolve() != original_a
        assert (copy_b / "current").resolve() == original_b
        assert len(list((copy_a / "releases").iterdir())) >= 2
        assert (copy_b / "current" / "records.jsonl").read_text(encoding="utf-8") == untouched
        assert (copy_b / "releases").resolve() != (copy_a / "releases").resolve()
    finally:
        server.shutdown()


@pytest.mark.skipif(shutil.which("bash") is None, reason="the installer is a bash script")
def test_a_failed_health_check_rolls_the_copy_back(tmp_path):
    server, health_url = _health_server()
    bindir = _stub_systemctl(tmp_path)
    bundle = _synthetic_bundle(tmp_path, "bundle-a")
    replacement = _synthetic_bundle(tmp_path, "bundle-b")
    root = tmp_path / "copy"

    try:
        assert _install(bundle, root, health_url, bindir).returncode == 0
        good = (root / "current").resolve()
        server.shutdown()  # the copy's health endpoint disappears
        # A different bundle: re-installing the same one is refused earlier, as an existing release.
        failed = _install(replacement, root, health_url, bindir)
        assert failed.returncode == 1
        assert "rolled back" in failed.stderr or "health check failed" in failed.stderr
        assert (root / "current").resolve() == good
    finally:
        server.shutdown()
