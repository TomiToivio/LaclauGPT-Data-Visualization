"""Build the versioned application release a copied AI26 demo installs from (#342).

The demo copy is two artefacts, not one: a **data bundle** (the dashboard's content) and an **application
release** (the code and assets that render it). `export_ai26_demo_bundle.py` builds the first;
`update_ai26_demo_release.sh` installs either. Nothing built the second, so a copy had to clone this
repository and reconstruct its runtime — which is exactly the manual step the issue asks to remove.

What this produces, from the working tree:

    ai26-demo-app-<version>.tar.gz      the application, docs, units and scripts a copy needs
    ai26-demo-app-<version>.tar.gz.sha256
    ai26-demo-app-<version>.manifest.json

and the manifest records what a recipient needs to trust it: the source commit, build date, the Python
version it was built with, the supported platform, the dashboard's schema version, every member with its
SHA-256, and the archive's own checksum.

Deliberate exclusions, asserted by tests: `.git`, virtualenvs, caches, tests, private data, and every
`.env`-shaped file. A release that quietly carried a host's `.env` would be the worst possible artefact to
hand over, so the exclusion is a rule here rather than a convention.

``--check`` verifies an existing archive against its manifest (and the sidecar against the archive), which is
what a recipient runs before installing.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import subprocess
import sys
import tarfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

#: Members a copy needs, relative to the repository root. Each is a directory or file; missing ones are an
#: error, because a release that silently omits the dashboard is worse than a failedbuild.
INCLUDE = (
    "src/laclaugpt_visualization",
    "pyproject.toml",
    "uv.lock",
    "requirements-lock.txt",
    "README.md",
    "LICENSE",
    "docs/AI26_DASHBOARD_HANDOVER.md",
    "docs/ai26-demo-handover.md",
    "deploy/laclaugpt-visualization-public-demo.service.example",
    "deploy/ai26-demo.env.example",
    "scripts/update_ai26_demo_release.sh",
    "scripts/export_ai26_demo_bundle.py",
    "scripts/verify_ai26_demo_snapshot.py",
    "scripts/install_ai26_demo_runtime.sh",
    "deploy/ai26-demo-linux-py312.lock",
    "deploy/ai26-demo-pyproject.sha256",
    "scripts/audit_ai26_demo_snapshot.py",
    "scripts/run_ai26_dashboard.sh",
)

#: Never shipped. The check is on the *name*, so a future directory cannot smuggle these in.
EXCLUDE_PARTS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "node_modules",
        "tests",
        "data",
    }
)
EXCLUDE_SUFFIXES = (".pyc", ".pyo")
EXCLUDE_NAMES = (".env", ".envrc")
#: Research workbench pages are not part of the public copy's surface. They are refused at runtime
#: in demo mode (#351), but omitting them from the public archive means a copy cannot expose them
#: through Streamlit's automatic multipage navigation at all.
EXCLUDE_PREFIXES = ("src/laclaugpt_visualization/pages",)

SCHEMA_VERSION = "ai26-dashboard-v1"


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def _excluded(relative: Path) -> bool:
    if any(part in EXCLUDE_PARTS for part in relative.parts):
        return True
    normalized = relative.as_posix()
    if any(
        normalized == prefix or normalized.startswith(f"{prefix}/") for prefix in EXCLUDE_PREFIXES
    ):
        return True
    if relative.name in EXCLUDE_NAMES or relative.name.startswith(".env."):
        return True
    return relative.suffix in EXCLUDE_SUFFIXES


def collect_members() -> list[Path]:
    """Every file the release carries, sorted, so two builds of one commit list identically."""
    members: list[Path] = []
    missing: list[str] = []
    for entry in INCLUDE:
        target = REPO / entry
        if not target.exists():
            missing.append(entry)
            continue
        if target.is_file():
            members.append(target.relative_to(REPO))
            continue
        for path in sorted(target.rglob("*")):
            if path.is_file() and not _excluded(path.relative_to(REPO)):
                members.append(path.relative_to(REPO))
    if missing:
        raise SystemExit(
            f"release is incomplete; missing from the repository: {', '.join(missing)}"
        )
    return sorted(set(members))


def build(out_dir: Path, *, version: str | None = None, reproducible: bool = True) -> dict:
    """Write the archive, its sidecar and its manifest; return the manifest."""
    commit = _git_commit()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    version = version or f"{stamp}-{commit[:8]}"
    archive_name = f"ai26-demo-app-{version}.tar.gz"
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / archive_name

    members = collect_members()
    files: list[dict[str, object]] = []
    epoch = 0 if reproducible else int(time.time())

    # The artefact states its own provenance: a copy has no .git, and its operator should not have to set an
    # environment variable for the dashboard to say which build it is running.
    release_note = json.dumps(
        {"release_version": version, "source_commit": commit, "build_date_utc": stamp},
        indent=2,
        sort_keys=True,
    ).encode("utf-8")
    release_note_members = (
        "ai26-demo-app/RELEASE.json",
        # Also inside the package, so it survives `pip install` into a copy's virtualenv.
        "ai26-demo-app/src/laclaugpt_visualization/RELEASE.json",
    )

    with tarfile.open(archive_path, "w:gz") as archive:
        for relative in members:
            payload = (REPO / relative).read_bytes()
            files.append(
                {"path": relative.as_posix(), "bytes": len(payload), "sha256": _sha256(payload)}
            )
            info = tarfile.TarInfo(f"ai26-demo-app/{relative.as_posix()}")
            info.size = len(payload)
            # Reproducible: no build machine's mtimes leak into the archive.
            info.mtime = epoch
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(payload))

        for member_name in release_note_members:
            note = tarfile.TarInfo(member_name)
            note.size = len(release_note)
            note.mtime = epoch
            note.mode = 0o644
            archive.addfile(note, io.BytesIO(release_note))
            files.append(
                {"path": member_name.removeprefix("ai26-demo-app/"),
                 "bytes": len(release_note), "sha256": _sha256(release_note)}
            )

    archive_bytes = archive_path.read_bytes()
    archive_sha = _sha256(archive_bytes)
    (out_dir / f"{archive_name}.sha256").write_text(
        f"{archive_sha}  {archive_name}\n", encoding="utf-8"
    )

    manifest = {
        "schema": "laclaugpt.ai26-demo-app-release.v1",
        "release_version": version,
        "source_commit": commit,
        "build_date_utc": stamp,
        "built_with_python": platform.python_version(),
        "supported_platform": f"{sys.platform}-{platform.machine()}",
        "requires_python": ">=3.11",
        "dashboard_schema_version": SCHEMA_VERSION,
        "archive": {"name": archive_name, "bytes": len(archive_bytes), "sha256": archive_sha},
        "files": files,
        "file_count": len(files),
        "excluded": {
            "parts": sorted(EXCLUDE_PARTS),
            "suffixes": list(EXCLUDE_SUFFIXES),
            "names": list(EXCLUDE_NAMES),
            "reason": "no VCS, virtualenv, cache, test, private data or .env material may travel with a release",
        },
        "install": [
            "sha256sum -c ai26-demo-app-<version>.tar.gz.sha256",
            "tar -xzf ai26-demo-app-<version>.tar.gz",
            "cd ai26-demo-app && bash scripts/install_ai26_demo_runtime.sh",
            "# installer enforces --require-hashes against deploy/ai26-demo-linux-py312.lock",
            "cp deploy/ai26-demo.env.example deploy/ai26-demo.env   # fill in, never commit",
            "scripts/update_ai26_demo_release.sh --bundle <data bundle> --manifest-sha256 <authenticated digest> --root <demo root>",
        ],
        "contains_no": ["credentials", "private data", ".env files", "tests", "virtualenvs"],
    }
    manifest_path = out_dir / f"ai26-demo-app-{version}.manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"manifest": manifest, "archive": archive_path, "manifest_path": manifest_path}


def check(archive_path: Path, manifest_path: Path) -> list[str]:
    """Everything that makes a downloaded release untrustworthy, named."""
    problems: list[str] = []
    if not archive_path.exists():
        return [f"archive is missing: {archive_path.name}"]
    if not manifest_path.exists():
        return [f"manifest is missing: {manifest_path.name}"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload = archive_path.read_bytes()
    if _sha256(payload) != manifest["archive"]["sha256"]:
        problems.append("archive does not match the manifest checksum")
    sidecar = archive_path.with_name(archive_path.name + ".sha256")
    if sidecar.exists():
        parts = sidecar.read_text(encoding="utf-8").split()
        if not parts:
            problems.append("sidecar checksum file is empty")
        elif parts[0] != _sha256(payload):
            problems.append("sidecar checksum does not match the archive")
    else:
        problems.append("sidecar checksum file is missing")
    with tarfile.open(archive_path, "r:gz") as archive:
        names = {member.name for member in archive.getmembers() if member.isfile()}
        for entry in manifest["files"]:
            member = f"ai26-demo-app/{entry['path']}"
            if member not in names:
                problems.append(
                    f"manifest lists a file the archive does not contain: {entry['path']}"
                )
                continue
            if _sha256(archive.extractfile(member).read()) != entry["sha256"]:  # type: ignore[union-attr]
                problems.append(f"file contents do not match the manifest: {entry['path']}")
        unexpected = names - {f"ai26-demo-app/{entry['path']}" for entry in manifest["files"]}
        if unexpected:
            problems.append(
                f"archive carries files the manifest does not list: {sorted(unexpected)[:3]}"
            )
        for name in names:
            lowered = name.casefold()
            if "/.env" in lowered or lowered.endswith(".env"):
                problems.append(f"release contains an environment file: {name}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, default=REPO / "dist", help="where the release is written"
    )
    parser.add_argument("--version", default=None)
    parser.add_argument(
        "--no-reproducible", action="store_true", help="keep real mtimes in the archive"
    )
    parser.add_argument(
        "--check", type=Path, default=None, help="verify an existing archive instead of building"
    )
    args = parser.parse_args(argv)

    if args.check is not None:
        archive = args.check
        manifest = archive.with_name(archive.name.replace(".tar.gz", ".manifest.json"))
        problems = check(archive, manifest)
        if problems:
            print(json.dumps({"ok": False, "problems": problems}, indent=2))
            return 1
        print(json.dumps({"ok": True, "archive": archive.name}, indent=2))
        return 0

    built = build(args.out, version=args.version, reproducible=not args.no_reproducible)
    manifest = built["manifest"]
    print(
        json.dumps(
            {
                "ok": True,
                "archive": manifest["archive"]["name"],
                "sha256": manifest["archive"]["sha256"],
                "bytes": manifest["archive"]["bytes"],
                "files": manifest["file_count"],
                "source_commit": manifest["source_commit"],
                "manifest": built["manifest_path"].name,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
