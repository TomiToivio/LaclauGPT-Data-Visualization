"""A public AI26 copy must be promotable, reversible and independent — tested, not asserted (#342, 1A).

The updater already refused tampered bundles in a dry run. What nobody had exercised is the part
that runs on the public host: stage, atomic switch, health check, rollback, and two installations
made from the same release that never touch each other. Those are the properties an operator needs
at 03:00 with a broken snapshot, so they are pinned here with real directories, a real switch and a
stub service manager.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / "scripts" / "update_ai26_demo_release.sh"
EXPORTER = ROOT / "scripts" / "export_ai26_demo_bundle.py"


class _Health(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        code = 500 if self.server.failing else 200  # type: ignore[attr-defined]
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"ok" if code == 200 else b"down")

    def log_message(self, fmt: str, *args) -> None:
        pass


@pytest.fixture
def health():
    """A health endpoint whose answer the test can flip, standing in for the dashboard."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Health)
    server.failing = False  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def fake_systemctl(tmp_path: Path, monkeypatch) -> Path:
    """`systemctl restart` is stubbed: this test is about promotion, not about the service manager."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "systemctl"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return stub


def _bundle(path: Path, *, generated_at: datetime, records: int = 3) -> Path:
    """A synthetic bundle the exporter itself would produce, with a caller-chosen generation."""
    subprocess.run(
        [sys.executable, str(EXPORTER), "--synthetic", "--output", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["generated_at"] = generated_at.isoformat()
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return path


def _manifest_sha(bundle: Path) -> str:
    import hashlib

    return hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest()


def _promote(
    bundle: Path, root: Path, health_url: str, *, stamp: str
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "bash",
            str(UPDATER),
            "--bundle",
            str(bundle),
            "--root",
            str(root),
            "--service",
            "ai26-demo-test.service",
            "--health-url",
            health_url,
            "--stamp",
            stamp,
            "--manifest-sha256",
            _manifest_sha(bundle),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=180,
    )


def _url(server: ThreadingHTTPServer) -> str:
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/_stcore/health"


def test_a_verified_bundle_is_promoted_and_current_switches(
    tmp_path: Path, health, fake_systemctl
) -> None:
    bundle = _bundle(tmp_path / "bundle", generated_at=datetime.now(UTC))
    root = tmp_path / "demo"
    result = _promote(bundle, root, _url(health), stamp="r1")
    assert result.returncode == 0, result.stderr
    current = root / "current"
    assert current.is_symlink()
    assert (current / "records.jsonl").is_file()
    served = json.loads((current / "manifest.json").read_text(encoding="utf-8"))
    assert "records.jsonl" in served["files"]


def test_an_unhealthy_service_puts_the_previous_release_back(
    tmp_path: Path, health, fake_systemctl
) -> None:
    first = _bundle(tmp_path / "b1", generated_at=datetime.now(UTC))
    root = tmp_path / "demo"
    ok = _promote(first, root, _url(health), stamp="r1")
    assert ok.returncode == 0, ok.stderr
    served_before = (root / "current").resolve()

    health.failing = True  # type: ignore[attr-defined]
    later = _bundle(tmp_path / "b2", generated_at=datetime.now(UTC) + timedelta(hours=1))
    bad = _promote(later, root, _url(health), stamp="r2")
    assert bad.returncode != 0
    assert "rolled back" in bad.stderr.lower()
    assert (root / "current").resolve() == served_before


def test_two_installations_from_one_release_do_not_touch_each_other(
    tmp_path: Path, fake_systemctl
) -> None:
    """Two copies, one artefact: separate roots, separate state, no cross-write (#342, 1A)."""
    servers = []
    try:
        for _ in range(2):
            server = ThreadingHTTPServer(("127.0.0.1", 0), _Health)
            server.failing = False  # type: ignore[attr-defined]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            servers.append(server)

        bundle = _bundle(tmp_path / "bundle", generated_at=datetime.now(UTC))
        root_a, root_b = tmp_path / "a", tmp_path / "b"
        for root, server, stamp in ((root_a, servers[0], "copy-a"), (root_b, servers[1], "copy-b")):
            done = _promote(bundle, root, _url(server), stamp=stamp)
            assert done.returncode == 0, done.stderr

        assert (root_a / "current").resolve() != (root_b / "current").resolve()
        assert (root_a / "releases").resolve().parent != (root_b / "releases").resolve().parent
        served_b_before = (root_b / "current").resolve()

        # Updating copy A must leave copy B's served release untouched.
        newer = _bundle(tmp_path / "b2", generated_at=datetime.now(UTC) + timedelta(hours=1))
        again = _promote(newer, root_a, _url(servers[0]), stamp="copy-a-2")
        assert again.returncode == 0, again.stderr
        assert (root_b / "current").resolve() == served_b_before
        assert (root_b / "releases").joinpath("copy-b").is_dir()
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


def test_a_replayed_or_stale_generation_is_refused(tmp_path: Path, health, fake_systemctl) -> None:
    start = datetime.now(UTC)
    root = tmp_path / "demo"
    first = _bundle(tmp_path / "b1", generated_at=start)
    assert _promote(first, root, _url(health), stamp="r1").returncode == 0
    served_before = (root / "current").resolve()

    older = _bundle(tmp_path / "b0", generated_at=start - timedelta(days=1))
    stale = _promote(older, root, _url(health), stamp="r0")
    assert stale.returncode != 0
    assert "replay" in stale.stderr.lower() or "stale" in stale.stderr.lower()
    assert (root / "current").resolve() == served_before


def test_a_tampered_record_file_is_refused_and_nothing_is_promoted(
    tmp_path: Path, health, fake_systemctl
) -> None:
    bundle = _bundle(tmp_path / "bundle", generated_at=datetime.now(UTC))
    records = bundle / "records.jsonl"
    records.write_bytes(records.read_bytes() + b'{"tampered": true}\n')
    root = tmp_path / "demo"
    result = _promote(bundle, root, _url(health), stamp="bad")
    assert result.returncode != 0
    assert not (root / "current").exists()
    assert not (root / "releases" / "bad").exists()


@pytest.fixture(autouse=True)
def _no_leftover_env(monkeypatch):
    """The updater must not depend on the caller's LACLAUGPT_* variables."""
    for key in list(os.environ):
        if key.startswith("LACLAUGPT_"):
            monkeypatch.delenv(key, raising=False)
    yield
