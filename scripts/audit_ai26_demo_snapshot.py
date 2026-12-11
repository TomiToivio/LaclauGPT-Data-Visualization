#!/usr/bin/env python3
"""Audit a received AI26 demo snapshot *before* a public updater promotes it (#342, #366).

Checks every JSONL record and the entire graph, verifies the manifest's per-file SHA-256,
checks declared record count and enforces AI26-only scope. This is a recipient-side safety gate,
not a substitute for an independent legal review or an authenticated signature on the manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from export_ai26_demo_bundle import audit_public_payload, audit_public_record


def _digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def audit_received_bundle(directory: Path) -> int:
    root = directory.resolve(strict=True)
    manifest_path = root / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("missing or symlinked manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) not in (
        {"records.jsonl"}, {"records.jsonl", "graph.json"}
    ):
        raise ValueError("unexpected snapshot file set")
    for name, digest in files.items():
        target = root / name
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"missing or symlinked {name}")
        if not isinstance(digest, str) or _digest(target) != digest:
            raise ValueError(f"checksum mismatch for {name}")

    count = 0
    with (root / "records.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                raise ValueError(f"blank record at index {count}")
            record: Any = json.loads(line)
            if not isinstance(record, dict) or record.get("project_id") != "ai26":
                raise ValueError(f"record {count}: not explicitly AI26")
            audit_public_record(record)
            audit_public_payload(record, location=f"records[{count}]")
            count += 1
    if count <= 0 or count != manifest.get("records"):
        raise ValueError("manifest record count mismatch")

    if "graph.json" in files:
        graph = json.loads((root / "graph.json").read_text(encoding="utf-8"))
        if not isinstance(graph, dict):
            raise ValueError("graph must be an object")
        audit_public_payload(graph, graph=True, location="graph")
        raise ValueError("graph publication requires role-reviewed provenance")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    try:
        count = audit_received_bundle(args.bundle)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        # Avoid echoing raw data or credential-bearing values from the received payload.
        parser.exit(1, f"rejected: {type(exc).__name__} (received snapshot failed privacy/scope checks)\n")
    print(f"received snapshot audit passed: {count} AI26-only records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
