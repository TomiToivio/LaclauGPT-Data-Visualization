#!/usr/bin/env python3
"""Generate or check the README page-to-file map (#410).

    python tools/pages_map.py --write     # rewrite the block from page_index.py
    python tools/pages_map.py --check     # exit 1 if the README has drifted

The map is generated rather than maintained by hand, because a hand-maintained map of a moving
repository is wrong within a week and nobody notices. `--check` runs in the test suite, so a page that
is renamed without updating the index fails a test rather than misleading a reader.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from laclaugpt_visualization.page_index import (
    END_MARKER,
    START_MARKER,
    render_markdown,
)

README = ROOT / "README.md"


def replace_block(readme: str, block: str) -> str:
    """Replace everything between the markers, leaving the rest of the README untouched."""
    start = readme.find(START_MARKER)
    end = readme.find(END_MARKER)
    if start < 0 or end < 0 or end < start:
        raise SystemExit(f"README has no {START_MARKER} … {END_MARKER} block to fill")
    return readme[:start] + block + readme[end + len(END_MARKER) :]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the generated block")
    parser.add_argument("--check", action="store_true", help="fail if the README block is stale")
    args = parser.parse_args(argv)
    if not (args.write or args.check):
        parser.error("choose --write or --check")

    current = README.read_text(encoding="utf-8")
    block = render_markdown()
    updated = replace_block(current, block)
    if args.write:
        README.write_text(updated, encoding="utf-8")
        return 0
    if updated != current:
        print("README page map is stale; run: python tools/pages_map.py --write", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
