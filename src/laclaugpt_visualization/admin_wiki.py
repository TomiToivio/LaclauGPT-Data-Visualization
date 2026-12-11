"""Entity wiki for the private admin dashboard (issue #346).

Repository-backed canonical entity store: one JSON file per entity plus one
append-only revision log per entity. No embeddings, no LLM, no new mandatory
backend — exact lookup is a file read. Revision history is an audit trail
(actor, timestamp, before/after, reason); rollback restores a snapshot as the
new canonical record and never rewrites history.

The domain layer never sees credentials: callers gate through the admin
profile (admin_profile.py) and the plugin permission system (plugins.py).
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

ENTITY_TYPES = (
    "concept",
    "signifier",
    "person",
    "organization",
    "place",
    "material_object",
    "theory",
    "method",
)

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")


class WikiError(ValueError):
    """A domain error from the entity wiki: validation, missing entity, conflict."""


@dataclass(frozen=True)
class Entity:
    """The canonical, human-editable wiki record."""

    entity_id: str
    canonical_name: str
    entity_type: str
    aliases: tuple[str, ...] = ()
    labels: dict[str, str] = field(default_factory=dict)
    description: str = ""
    scopes: tuple[str, ...] = ()
    relations: tuple["Relation", ...] = ()
    sources: tuple[str, ...] = ()
    created_at: str = ""
    updated_at: str = ""
    revision: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "canonical_name": self.canonical_name,
            "entity_type": self.entity_type,
            "aliases": list(self.aliases),
            "labels": dict(self.labels),
            "description": self.description,
            "scopes": list(self.scopes),
            "relations": [
                {
                    "target_id": r.target_id,
                    "relation_type": r.relation_type,
                    "target_name": r.target_name,
                    "note": r.note,
                    "sources": list(r.sources),
                }
                for r in self.relations
            ],
            "sources": list(self.sources),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "revision": self.revision,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Entity":
        raw_relations = data.get("relations") or []
        relations = tuple(
            Relation(
                target_id=item.get("target_id") or "",
                relation_type=item.get("relation_type") or "",
                target_name=item.get("target_name") or "",
                note=item.get("note") or "",
                sources=tuple(item.get("sources") or ()),
            )
            for item in raw_relations
        )
        return cls(
            entity_id=data["entity_id"],
            canonical_name=data["canonical_name"],
            entity_type=data.get("entity_type") or "concept",
            aliases=tuple(data.get("aliases") or ()),
            labels=dict(data.get("labels") or {}),
            description=data.get("description") or "",
            scopes=tuple(data.get("scopes") or ()),
            relations=relations,
            sources=tuple(data.get("sources") or ()),
            created_at=data.get("created_at") or "",
            updated_at=data.get("updated_at") or "",
            revision=int(data.get("revision") or 0),
        )


@dataclass(frozen=True)
class Relation:
    """A typed, audited relationship to another entity."""

    target_id: str
    relation_type: str
    target_name: str = ""
    note: str = ""
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class Revision:
    """One audited change to one entity."""

    entity_id: str
    revision: int
    actor: str
    timestamp: str
    reason: str
    before: dict[str, Any]
    after: dict[str, Any]

    def to_line(self) -> str:
        return json.dumps(
            {
                "entity_id": self.entity_id,
                "revision": self.revision,
                "actor": self.actor,
                "timestamp": self.timestamp,
                "reason": self.reason,
                "before": self.before,
                "after": self.after,
            },
            ensure_ascii=False,
            sort_keys=True,
        )


def validate_entity_id(entity_id: str) -> str:
    if not isinstance(entity_id, str) or not _ID_RE.match(entity_id):
        raise WikiError(
            "entity_id must match ^[a-z0-9][a-z0-9._:-]{0,127}$ "
            f"(got {entity_id!r})"
        )
    return entity_id


def validate_entity(entity: Entity) -> None:
    validate_entity_id(entity.entity_id)
    if not entity.canonical_name.strip():
        raise WikiError("canonical_name must not be empty")
    if entity.entity_type not in ENTITY_TYPES:
        raise WikiError(f"entity_type must be one of {ENTITY_TYPES} (got {entity.entity_type!r})")
    for alias in entity.aliases:
        if not alias.strip():
            raise WikiError("aliases must not contain empty entries")


def _iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class EntityWiki:
    """Repository-backed entity store with exact lookup and revision history.

    Layout under ``root``:

    - ``wiki/entities/<id>.json`` — canonical record.
    - ``wiki/revisions/<id>.jsonl`` — append-only audit trail.
    """

    def __init__(self, root: Path, *, now: Any | None = None) -> None:
        self.root = Path(root)
        self.entities_dir = self.root / "wiki" / "entities"
        self.revisions_dir = self.root / "wiki" / "revisions"
        self._now = now or _iso_now

    def _entity_path(self, entity_id: str) -> Path:
        return self.entities_dir / f"{entity_id}.json"

    def _revisions_path(self, entity_id: str) -> Path:
        return self.revisions_dir / f"{entity_id}.jsonl"

    def _stamp(self) -> str:
        return self._now() if callable(self._now) else self._now

    def _atomic_write_json(self, path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with open(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.write("\n")
            shutil.move(tmp, path)
        finally:
            if Path(tmp).exists():
                Path(tmp).unlink()

    def _append_revision_line(self, path: Path, revision: Revision) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(revision.to_line() + "\n")

    # ---- read side ----

    def get(self, entity_id: str) -> Entity | None:
        validate_entity_id(entity_id)
        path = self._entity_path(entity_id)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise WikiError(f"corrupt entity file {path}: {exc}") from exc
        return Entity.from_dict(data)

    def exists(self, entity_id: str) -> bool:
        validate_entity_id(entity_id)
        return self._entity_path(entity_id).exists()

    def exact_lookup(self, name: str) -> Entity | None:
        """Exact lookup by canonical name or alias. No embeddings, no LLM."""
        needle = name.strip().casefold()
        if not needle:
            return None
        for path in sorted(self.entities_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            candidate = Entity.from_dict(data)
            names = [candidate.canonical_name, *candidate.aliases]
            if any(item.strip().casefold() == needle for item in names):
                return candidate
        return None

    def list_entities(
        self,
        *,
        entity_type: str | None = None,
        scope: str | None = None,
    ) -> list[Entity]:
        result: list[Entity] = []
        if not self.entities_dir.exists():
            return result
        for path in sorted(self.entities_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            entity = Entity.from_dict(data)
            if entity_type is not None and entity.entity_type != entity_type:
                continue
            if scope is not None and scope not in entity.scopes:
                continue
            result.append(entity)
        return result

    def search(self, query: str, *, limit: int = 50) -> list[Entity]:
        """Simple case-insensitive substring search over names/aliases/description."""
        needle = query.strip().casefold()
        if not needle:
            return []
        hits = []
        for path in sorted(self.entities_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            entity = Entity.from_dict(data)
            haystack = " ".join(
                [
                    entity.canonical_name,
                    *entity.aliases,
                    *entity.labels.values(),
                    entity.description,
                ]
            ).casefold()
            if needle in haystack:
                hits.append(entity)
                if len(hits) >= limit:
                    break
        return hits

    def revisions(self, entity_id: str) -> list[Revision]:
        validate_entity_id(entity_id)
        path = self._revisions_path(entity_id)
        if not path.exists():
            return []
        out: list[Revision] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise WikiError(f"corrupt revision log {path}: {exc}") from exc
            out.append(
                Revision(
                    entity_id=data["entity_id"],
                    revision=int(data["revision"]),
                    actor=data["actor"],
                    timestamp=data["timestamp"],
                    reason=data["reason"],
                    before=data["before"],
                    after=data["after"],
                )
            )
        return out

    # ---- write side ----

    def create(
        self,
        entity: Entity,
        *,
        actor: str,
        reason: str = "",
    ) -> Entity:
        validate_entity(entity)
        if self.exists(entity.entity_id):
            raise WikiError(f"entity {entity.entity_id!r} already exists")
        stamp = self._stamp()
        record = Entity(
            entity_id=entity.entity_id,
            canonical_name=entity.canonical_name,
            entity_type=entity.entity_type,
            aliases=entity.aliases,
            labels=entity.labels,
            description=entity.description,
            scopes=entity.scopes,
            relations=entity.relations,
            sources=entity.sources,
            created_at=stamp,
            updated_at=stamp,
            revision=1,
        )
        self._atomic_write_json(self._entity_path(record.entity_id), record.to_dict())
        before: dict[str, Any] = {}
        self._append_revision_line(
            self._revisions_path(record.entity_id),
            Revision(
                entity_id=record.entity_id,
                revision=1,
                actor=actor,
                timestamp=stamp,
                reason=reason or "create",
                before=before,
                after=record.to_dict(),
            ),
        )
        return record

    def update(
        self,
        entity_id: str,
        *,
        actor: str,
        reason: str,
        changes: dict[str, Any],
    ) -> Entity:
        current = self.get(entity_id)
        if current is None:
            raise WikiError(f"entity {entity_id!r} not found")
        allowed = {
            "canonical_name",
            "entity_type",
            "aliases",
            "labels",
            "description",
            "scopes",
            "relations",
            "sources",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise WikiError(f"cannot change read-only fields: {sorted(unknown)}")
        data = current.to_dict()
        for key in ("aliases", "scopes", "sources"):
            if key in changes:
                data[key] = list(changes[key])
        for key in ("labels",):
            if key in changes:
                data[key] = dict(changes[key])
        if "relations" in changes:
            data["relations"] = [
                {
                    "target_id": item.target_id,
                    "relation_type": item.relation_type,
                    "target_name": item.target_name,
                    "note": item.note,
                    "sources": list(item.sources),
                }
                for item in changes["relations"]
            ]
        for key in ("canonical_name", "entity_type", "description"):
            if key in changes:
                data[key] = changes[key]
        data["revision"] = int(current.revision) + 1
        data["updated_at"] = self._stamp()
        updated = Entity.from_dict(data)
        validate_entity(updated)
        self._atomic_write_json(self._entity_path(updated.entity_id), updated.to_dict())
        self._append_revision_line(
            self._revisions_path(updated.entity_id),
            Revision(
                entity_id=updated.entity_id,
                revision=updated.revision,
                actor=actor,
                timestamp=updated.updated_at,
                reason=reason,
                before=current.to_dict(),
                after=updated.to_dict(),
            ),
        )
        return updated

    def rollback(
        self,
        entity_id: str,
        revision: int,
        *,
        actor: str,
        reason: str = "",
    ) -> Entity:
        """Restore a past revision as the new canonical record; history is preserved."""
        history = self.revisions(entity_id)
        if not history:
            raise WikiError(f"entity {entity_id!r} has no revision history")
        target = next((r for r in history if r.revision == revision), None)
        if target is None:
            raise WikiError(f"revision {revision} not found for entity {entity_id!r}")
        current = self.get(entity_id)
        if current is None:
            raise WikiError(f"entity {entity_id!r} not found")
        restored_data = dict(target.after)
        restored_data["revision"] = int(current.revision) + 1
        restored_data["updated_at"] = self._stamp()
        restored = Entity.from_dict(restored_data)
        validate_entity(restored)
        self._atomic_write_json(self._entity_path(restored.entity_id), restored.to_dict())
        self._append_revision_line(
            self._revisions_path(restored.entity_id),
            Revision(
                entity_id=restored.entity_id,
                revision=restored.revision,
                actor=actor,
                timestamp=restored.updated_at,
                reason=reason or f"rollback to revision {revision}",
                before=current.to_dict(),
                after=restored.to_dict(),
            ),
        )
        return restored