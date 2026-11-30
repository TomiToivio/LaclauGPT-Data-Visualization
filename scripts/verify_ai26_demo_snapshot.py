"""Independently verify a received snapshot before promotion (issue #366)."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from export_ai26_demo_bundle import _sha256, audit_public_payload, audit_public_record


def verify(root: Path, expected_manifest: str | None, *, synthetic_only: bool = False) -> dict:
    path = root / "manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing regular manifest")
    if expected_manifest and _sha256(path) != expected_manifest:
        raise ValueError("trusted manifest digest mismatch")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not expected_manifest and not (synthetic_only and manifest.get("source") == "synthetic"):
        raise ValueError("independently authenticated manifest digest required")
    if not re.fullmatch(r"[0-9a-f]{40}", manifest.get("code_revision", "")):
        raise ValueError("exact source revision required")
    files = manifest.get("files")
    if not isinstance(files, dict) or set(files) != {"records.jsonl"}:
        raise ValueError("graph and unknown artifacts held pending isolation audit")
    records = root / "records.jsonl"
    if records.is_symlink() or not records.is_file() or _sha256(records) != files["records.jsonl"]:
        raise ValueError("checksum mismatch for records.jsonl")
    count = 0
    with records.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            audit_public_record(row)
            audit_public_payload(row)
            count += 1
    if not count or count != manifest.get("records"):
        raise ValueError("snapshot record count mismatch")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--synthetic-only", action="store_true")
    args = parser.parse_args()
    try:
        verify(args.bundle, args.manifest_sha256, synthetic_only=args.synthetic_only)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        parser.exit(2, f"snapshot rejected: {exc}\n")


if __name__ == "__main__":
    main()
