#!/usr/bin/env python3
"""Audit every row the demo exporter would publish, before a bundle is ever written (issue #366).

The handover requirement was to prove the *whole* exported corpus is free of private fields, not a
sample of it. This runs the exporter's own allowlist and its own audit over every stored analysis
result and reports what it finds. Read-only: it writes no bundle and no database row.

Exit code 0 means the corpus is publishable under the current rules; 1 means the exporter would now
refuse to write the bundle, and the printed list is what a human has to look at.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_exporter():
    path = ROOT / "scripts" / "export_ai26_demo_bundle.py"
    spec = importlib.util.spec_from_file_location("demo_exporter", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules["demo_exporter"] = module
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="audit only the first N results")
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    args = parser.parse_args()

    exporter = load_exporter()
    target = exporter._mongo_target_from_env()
    if target is None:
        print("no Mongo target configured", file=sys.stderr)
        return 2
    uri, database = target
    exporter.validate_export_scope(database)
    # This audit reads the AI26 collections only; a database that is not the configured AI26 store
    # has no corpus to audit here, and guessing at one would defeat the point of the check.
    print(f"auditing database {database!r}", file=sys.stderr)

    from pymongo import MongoClient

    client = MongoClient(uri)
    cursor = client[database]["ai26__analysis_results"].find({"project_id": "ai26"}, {"_id": 0})
    if args.limit:
        cursor = cursor.limit(args.limit)

    scanned = 0
    built = 0
    violations: list[str] = []
    deepest = 0

    def depth(value, level: int = 0) -> int:
        if isinstance(value, dict):
            return max([depth(item, level + 1) for item in value.values()] or [level])
        if isinstance(value, list):
            return max([depth(item, level + 1) for item in value] or [level])
        return level

    for index, document in enumerate(cursor):
        scanned += 1
        try:
            row = exporter.public_record(document)
            if row is not None:
                exporter.audit_public_record(row)
        except (ValueError, TypeError) as exc:
            violations.append(f"results[{index}]: {exc}")
            continue
        if row is None:
            continue
        built += 1
        deepest = max(deepest, depth(row))
        violations.extend(exporter.collect_public_violations(row, location=f"results[{index}]"))

    summary = {
        "results_scanned": scanned,
        "public_rows": built,
        "deepest_nesting": deepest,
        "violations": len(violations),
        "examples": violations[:10],
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"results scanned: {scanned}")
        print(f"public rows the exporter would publish: {built}")
        print(f"deepest structure audited: level {deepest}")
        print(f"violations: {len(violations)}")
        for problem in violations[:10]:
            print(f"  {problem}")
    return 0 if not violations else 1


if __name__ == "__main__":
    raise SystemExit(main())
