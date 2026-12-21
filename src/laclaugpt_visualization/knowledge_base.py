"""Knowledge-base guide, change ledger and revision state for the private dashboard (#330).

Read-only by design. The knowledge base is edited through the two-phase flow
described in ``knowledge_base/README.md`` (proposal in #330 → human review →
deploy); this module only *reads* the guide, the local ledger mirror, the
checksum manifest and the repository revision so the dashboard can show them.

Nothing here writes, promotes or creates a second registry.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path

GUIDE_REL = "knowledge_base/README.md"
GUIDE_FALLBACK_REL = "docs/knowledge/RESEARCHER_GUIDE.md"
LEDGER_REL = "knowledge_base/CHANGE_LEDGER.md"
CHECKSUM_REL = "knowledge_base/files.sha256"

#: Environment variables checked, in order, for the private repository root.
ROOT_ENV_KEYS = ("LACLAUGPT_KB_ROOT", "LACLAUGPT_PRIVATE_ROOT")

_ENTRY_RE = re.compile(r"^##\s+(?P<stamp>[0-9T:\-+Z.]+)\s+—\s+(?P<title>.+)$", re.MULTILINE)
_STATUS_RE = re.compile(r"^\*\*Status:\*\*\s*(?P<status>.+)$", re.MULTILINE)


@dataclass(frozen=True)
class LedgerEntry:
    """One change-ledger batch, parsed from the local mirror."""

    stamp: str
    title: str
    status: str = ""

    def matches(self, needle: str) -> bool:
        needle = needle.strip().casefold()
        if not needle:
            return True
        return needle in f"{self.stamp} {self.title} {self.status}".casefold()


@dataclass(frozen=True)
class ChecksumReport:
    """Result of re-hashing the manifest against the working tree."""

    checked: int
    ok: bool
    mismatched: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()

    @property
    def summary(self) -> str:
        if not self.checked:
            return "no checksum manifest"
        if self.ok:
            return f"{self.checked} file(s) match the manifest"
        parts = []
        if self.mismatched:
            parts.append(f"{len(self.mismatched)} changed")
        if self.missing:
            parts.append(f"{len(self.missing)} missing")
        return f"{self.checked} checked, " + ", ".join(parts)


def resolve_kb_root(
    env: Mapping[str, str] | None = None,
    fallbacks: Sequence[Path] | None = None,
) -> Path | None:
    """Locate the private repository that carries ``knowledge_base/``.

    Explicit environment wins; otherwise the conventional checkout paths are
    tried (injectable for tests). Absent everywhere, the page must say so
    instead of guessing a root.
    """
    env = os.environ if env is None else env
    for key in ROOT_ENV_KEYS:
        raw = (env.get(key) or "").strip()
        if not raw:
            continue
        candidate = Path(raw)
        if (candidate / "knowledge_base").is_dir():
            return candidate
    if fallbacks is None:
        # No absolute host paths in this public repository: the deployment sets
        # LACLAUGPT_KB_ROOT (or LACLAUGPT_PRIVATE_ROOT). Otherwise look for a
        # sibling checkout next to this repository, computed from this file.
        repo_root = Path(__file__).resolve().parents[2]
        fallbacks = (repo_root.parent / "LaclauGPT-Private", Path("LaclauGPT-Private"))
    for candidate in fallbacks:
        if (candidate / "knowledge_base").is_dir():
            return candidate
    return None


def load_guide(root: Path) -> tuple[str, Path] | None:
    """Return the canonical researcher guide and the path it came from."""
    for rel in (GUIDE_REL, GUIDE_FALLBACK_REL):
        path = root / rel
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace"), path
    return None


def parse_ledger(text: str) -> tuple[LedgerEntry, ...]:
    """Parse batch entries out of the ledger markdown (newest first)."""
    entries: list[LedgerEntry] = []
    for match in _ENTRY_RE.finditer(text or ""):
        tail = text[match.end():]
        status = ""
        status_match = _STATUS_RE.search(tail)
        if status_match:
            status = status_match.group("status").strip()
        entries.append(LedgerEntry(match.group("stamp").strip(), match.group("title").strip(), status))
    entries.sort(key=lambda entry: entry.stamp, reverse=True)
    return tuple(entries)


def load_ledger(root: Path) -> tuple[LedgerEntry, ...]:
    path = root / LEDGER_REL
    if not path.is_file():
        return ()
    return parse_ledger(path.read_text(encoding="utf-8", errors="replace"))


def checksum_report(root: Path) -> ChecksumReport:
    """Re-hash every manifest row. Cheap: the manifest is small by design."""
    manifest = root / CHECKSUM_REL
    if not manifest.is_file():
        return ChecksumReport(checked=0, ok=False)
    mismatched: list[str] = []
    missing: list[str] = []
    checked = 0
    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        expected, rel = parts[0].casefold(), parts[1].strip()
        path = root / rel
        if not path.is_file():
            missing.append(rel)
            continue
        checked += 1
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest.casefold() != expected:
            mismatched.append(rel)
    return ChecksumReport(
        checked=checked,
        ok=bool(checked) and not mismatched and not missing,
        mismatched=tuple(mismatched),
        missing=tuple(missing),
    )


def revision(root: Path) -> str:
    """Short git revision of the private checkout, or ``unknown`` without git."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def file_stamp(root: Path, rel: str) -> str:
    """ISO modification time of a knowledge-base file, for freshness display."""
    path = root / rel
    if not path.is_file():
        return "missing"
    from datetime import datetime

    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
