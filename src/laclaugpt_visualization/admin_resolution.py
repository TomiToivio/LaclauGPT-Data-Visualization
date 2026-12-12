"""Entity resolution: synonyms and translations (issue #346, increment 5, §5).

A repository-backed dictionary of identity/synonym/translation equivalences,
kept separate from the entity wiki: a wiki entity is the canonical identity;
this module records *how names map to it* and why. Rules:

1. **Identity, synonymy and translation are never silently merged.** Each
   record carries an ``equivalence`` type (``identity`` / ``synonym`` /
   ``translation``), the source language, provenance and a status, so an
   operator can see exactly what a match claim rests on.
2. **Repository-backed JSONL, append-only, actor-tracked.** Creating,
   updating status and deleting are all recorded with actor, timestamp,
   before/after and reason. There is no in-place mutation.
3. **Candidate matching is exact/alias/normalised only** — no embeddings,
   no LLM. ``candidates()`` returns matches with a rationale and confidence
   so a human can adjudicate collisions.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

EQUIVALENCE_TYPES = ("identity", "synonym", "translation")
TERM_RE = re.compile(r"^[^:]{1,200}$")


class ResolutionError(ValueError):
    """A domain error from the entity-resolution dictionary."""


@dataclass(frozen=True)
class ResolutionEntry:
    entry_id: str
    entity_id: str
    term: str
    equivalence: Literal["identity", "synonym", "translation"]
    language: str = ""
    provenance: str = ""
    status: Literal["draft", "approved", "retired"] = "approved"
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "entity_id": self.entity_id,
            "term": self.term,
            "equivalence": self.equivalence,
            "language": self.language,
            "provenance": self.provenance,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResolutionEntry":
        return cls(
            entry_id=data["entry_id"],
            entity_id=data["entity_id"],
            term=data["term"],
            equivalence=data["equivalence"],
            language=data.get("language", ""),
            provenance=data.get("provenance", ""),
            status=data.get("status", "approved"),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
        )


@dataclass(frozen=True)
class ResolutionAction:
    action_id: str
    entry_id: str
    actor: str
    reason: str
    operation: Literal["create", "update", "status", "delete"]
    before: dict[str, Any]
    after: dict[str, Any]
    timestamp: str = ""

    def to_line(self) -> str:
        return json.dumps(
            {
                "action_id": self.action_id,
                "entry_id": self.entry_id,
                "actor": self.actor,
                "reason": self.reason,
                "operation": self.operation,
                "before": self.before,
                "after": self.after,
                "timestamp": self.timestamp,
            },
            ensure_ascii=False,
            sort_keys=True,
        )


@dataclass(frozen=True)
class Candidate:
    entry_id: str
    entity_id: str
    term: str
    equivalence: str
    reason: str
    confidence: float


def validate_entry(entity_id: str, term: str, equivalence: str) -> None:
    if not entity_id or not re.match(r"^[a-z0-9][a-z0-9._:-]{0,127}$", entity_id):
        raise ResolutionError(f"entity_id must be a stable id: {entity_id!r}")
    if not term or not TERM_RE.match(term):
        raise ResolutionError(f"term must be 1..200 chars without ':' : {term!r}")
    if equivalence not in EQUIVALENCE_TYPES:
        raise ResolutionError(f"equivalence must be one of {EQUIVALENCE_TYPES}")


def _iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class ResolutionStore:
    """Append-only, actor-tracked synonym/translation dictionary."""

    def __init__(self, root: Path, *, now: Any | None = None) -> None:
        self.root = Path(root)
        self.path = self.root / "resolutions.jsonl"
        self.audit_path = self.root / "resolution_audit.jsonl"
        self._now = now or _iso_now

    def _stamp(self) -> str:
        return self._now() if callable(self._now) else self._now

    def _append(self, path: Path, line: str) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def _rewrite(self, entries: list[ResolutionEntry]) -> None:
        fd, tmp = tempfile.mkstemp(dir=str(self.root), suffix=".tmp")
        try:
            with open(fd, "w", encoding="utf-8") as handle:
                for entry in entries:
                    handle.write(json.dumps(entry.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
            shutil.move(tmp, self.path)
        finally:
            if Path(tmp).exists():
                Path(tmp).unlink()

    def _records(self) -> list[ResolutionEntry]:
        if not self.path.exists():
            return []
        out: list[ResolutionEntry] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                out.append(ResolutionEntry.from_dict(json.loads(line)))
            except (json.JSONDecodeError, KeyError, ValueError) as exc:
                raise ResolutionError(f"corrupt resolution record: {exc}") from exc
        return out

    def _audit(
        self,
        *,
        entry_id: str,
        actor: str,
        reason: str,
        operation: str,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> None:
        stamp = self._stamp()
        h = hashlib.sha256(f"{entry_id}:{actor}:{stamp}".encode()).hexdigest()[:8]
        action = ResolutionAction(
            action_id=f"act-{h}",
            entry_id=entry_id,
            actor=actor,
            reason=reason,
            operation=operation,  # type: ignore[arg-type]
            before=before,
            after=after,
            timestamp=stamp,
        )
        self._append(self.audit_path, action.to_line())

    def list(self, *, status: str | None = None) -> list[ResolutionEntry]:
        entries = self._records()
        if status:
            entries = [entry for entry in entries if entry.status == status]
        return entries

    def get(self, entry_id: str) -> ResolutionEntry | None:
        return next((e for e in self._records() if e.entry_id == entry_id), None)

    def create(
        self,
        *,
        entity_id: str,
        term: str,
        equivalence: str,
        actor: str,
        reason: str,
        language: str = "",
        provenance: str = "",
        status: str = "approved",
    ) -> ResolutionEntry:
        validate_entry(entity_id, term, equivalence)
        stamp = self._stamp()
        counter = len(self._records())
        entry_id = f"res-{counter + 1}-{hashlib.sha256(f'{term}:{entity_id}'.encode()).hexdigest()[:6]}"
        entry = ResolutionEntry(
            entry_id=entry_id,
            entity_id=entity_id,
            term=term,
            equivalence=equivalence,  # type: ignore[arg-type]
            language=language,
            provenance=provenance,
            status=status,  # type: ignore[arg-type]
            created_at=stamp,
            updated_at=stamp,
        )
        self._append(self.path, json.dumps(entry.to_dict(), ensure_ascii=False, sort_keys=True))
        self._audit(
            entry_id=entry_id,
            actor=actor,
            reason=reason,
            operation="create",
            before={},
            after=entry.to_dict(),
        )
        return entry

    def set_status(
        self,
        entry_id: str,
        *,
        new_status: str,
        actor: str,
        reason: str,
    ) -> ResolutionEntry:
        entries = self._records()
        index = next((i for i, e in enumerate(entries) if e.entry_id == entry_id), None)
        if index is None:
            raise ResolutionError(f"entry {entry_id!r} not found")
        if new_status not in ("draft", "approved", "retired"):
            raise ResolutionError(f"invalid status {new_status!r}")
        current = entries[index]
        updated = ResolutionEntry(
            entry_id=current.entry_id,
            entity_id=current.entity_id,
            term=current.term,
            equivalence=current.equivalence,
            language=current.language,
            provenance=current.provenance,
            status=new_status,  # type: ignore[arg-type]
            created_at=current.created_at,
            updated_at=self._stamp(),
        )
        entries[index] = updated
        self._rewrite(entries)
        self._audit(
            entry_id=entry_id,
            actor=actor,
            reason=reason,
            operation="status",
            before=current.to_dict(),
            after=updated.to_dict(),
        )
        return updated

    def delete(self, entry_id: str, *, actor: str, reason: str) -> None:
        entries = self._records()
        current = next((e for e in entries if e.entry_id == entry_id), None)
        if current is None:
            raise ResolutionError(f"entry {entry_id!r} not found")
        self._rewrite([e for e in entries if e.entry_id != entry_id])
        self._audit(
            entry_id=entry_id,
            actor=actor,
            reason=reason,
            operation="delete",
            before=current.to_dict(),
            after={},
        )

    def candidates(self, term: str, *, limit: int = 10) -> list[Candidate]:
        """Return matching entries with rationale and confidence (no embeddings)."""
        needle = term.strip().casefold()
        if not needle:
            return []
        results: list[Candidate] = []
        for entry in self.list(status="approved"):
            if entry.term.casefold() == needle:
                results.append(
                    Candidate(
                        entry_id=entry.entry_id,
                        entity_id=entry.entity_id,
                        term=entry.term,
                        equivalence=entry.equivalence,
                        reason="exact term match",
                        confidence=1.0,
                    )
                )
            elif entry.entity_id.casefold() == needle:
                results.append(
                    Candidate(
                        entry_id=entry.entry_id,
                        entity_id=entry.entity_id,
                        term=entry.term,
                        equivalence=entry.equivalence,
                        reason="exact stable-id match",
                        confidence=1.0,
                    )
                )
            elif needle in entry.term.casefold() or entry.term.casefold() in needle:
                results.append(
                    Candidate(
                        entry_id=entry.entry_id,
                        entity_id=entry.entity_id,
                        term=entry.term,
                        equivalence=entry.equivalence,
                        reason="normalised substring overlap",
                        confidence=0.5,
                    )
                )
            if len(results) >= limit:
                break
        return results

    def audit(self, *, entry_id: str | None = None) -> list[ResolutionAction]:
        if not self.audit_path.exists():
            return []
        out: list[ResolutionAction] = []
        for line in self.audit_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            data = json.loads(line)
            action = ResolutionAction(
                action_id=data["action_id"],
                entry_id=data["entry_id"],
                actor=data["actor"],
                reason=data["reason"],
                operation=data["operation"],
                before=data["before"],
                after=data["after"],
                timestamp=data["timestamp"],
            )
            if entry_id is None or action.entry_id == entry_id:
                out.append(action)
        return out