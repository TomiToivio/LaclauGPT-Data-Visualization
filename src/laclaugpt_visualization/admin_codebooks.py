"""Codebook layers and reviewable proposal ledger (issue #346, increment 3).

Domain layer for the admin dashboard's codebook/settings surface (§2). Two
rules shape it:

1. **No invented precedence.** Layers are loaded from a codebooks root and
   ordered explicitly by the operator (``layer_order``); the effective view
   only reports which layer provided each value and where a conflict exists.
   The Analysis resolver (#343) remains the authority for final precedence —
   this module shows the data and its origins, it does not assert it.
2. **Edits are reviewable proposals, never silent mutation.** The ledger is an
   append-only JSONL; a proposal carries actor, reason, a diff, and a status
   that only a human actor may advance. Applying a proposal is an explicit
   operator action after approval, outside this module.

No secrets are stored or displayed: only layer filenames, ids, versions,
fingerprints, and entry keys/text from codebook YAML (approved research
definitions, not credentials).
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

import yaml

_LAYER_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")


class CodebookError(ValueError):
    """A domain error from the codebook layer model or proposal ledger."""


@dataclass(frozen=True)
class CodebookLayer:
    layer_id: str
    path: str
    version: str = ""
    fingerprint: str = ""
    entries: dict[str, str] = field(default_factory=dict)
    raw_keys: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "layer_id": self.layer_id,
            "path": self.path,
            "version": self.version,
            "fingerprint": self.fingerprint,
            "entries": dict(self.entries),
            "raw_keys": list(self.raw_keys),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CodebookLayer":
        return cls(
            layer_id=data["layer_id"],
            path=data.get("path", ""),
            version=data.get("version", ""),
            fingerprint=data.get("fingerprint", ""),
            entries=dict(data.get("entries") or {}),
            raw_keys=tuple(data.get("raw_keys") or ()),
        )


@dataclass(frozen=True)
class EffectiveValue:
    key: str
    value: str
    origin_layer: str
    conflicting_layers: tuple[str, ...] = ()
    """Other layers that define the same key at the same precedence."""


@dataclass(frozen=True)
class EffectiveView:
    values: tuple[EffectiveValue, ...]

    def as_mapping(self) -> dict[str, str]:
        return {item.key: item.value for item in self.values}

    def conflicts(self) -> tuple[EffectiveValue, ...]:
        return tuple(item for item in self.values if item.conflicting_layers)


@dataclass(frozen=True)
class LayerDiff:
    layer_id: str
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    changed: tuple[tuple[str, str, str], ...] = ()
    """changed entries as (key, old_value, new_value)."""

    def summary(self) -> dict[str, int]:
        return {
            "added": len(self.added),
            "removed": len(self.removed),
            "changed": len(self.changed),
        }


PROPOSAL_STATUSES = ("draft", "reviewed", "approved", "rejected", "applied")


@dataclass(frozen=True)
class Proposal:
    proposal_id: str
    layer_id: str
    actor: str
    reason: str
    diff: dict[str, Any]
    status: Literal["draft", "reviewed", "approved", "rejected", "applied"]
    created_at: str
    updated_at: str = ""

    def to_line(self) -> str:
        return json.dumps(
            {
                "proposal_id": self.proposal_id,
                "layer_id": self.layer_id,
                "actor": self.actor,
                "reason": self.reason,
                "diff": self.diff,
                "status": self.status,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
            },
            ensure_ascii=False,
            sort_keys=True,
        )


def validate_layer_id(layer_id: str) -> str:
    if not isinstance(layer_id, str) or not _LAYER_ID_RE.match(layer_id):
        raise CodebookError(
            "layer_id must match ^[a-z0-9][a-z0-9._-]{0,127}$ "
            f"(got {layer_id!r})"
        )
    return layer_id


def fingerprint(layer: CodebookLayer) -> str:
    payload = json.dumps(
        {"layer_id": layer.layer_id, "version": layer.version, "entries": layer.entries},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def load_codebook_layer(path: Path) -> CodebookLayer:
    """Load one YAML codebook layer from a file.

    Shape is deliberately loose: a layer must carry an ``id`` and an
    ``entries`` mapping (entry key -> text). Other fields (``version``,
    ``name``...) are recorded when present and ignored otherwise.
    """
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, OSError) as exc:
        raise CodebookError(f"cannot read codebook layer {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CodebookError(f"codebook layer must be a mapping: {path}")
    layer_id = str(data.get("id") or Path(path).stem)
    validate_layer_id(layer_id)
    if "entries" not in data:
        raise CodebookError(f"codebook layer must define an 'entries' mapping: {path}")
    raw_entries = data.get("entries") or {}
    if not isinstance(raw_entries, dict):
        raise CodebookError(f"entries must be a mapping: {path}")
    entries = {
        str(key): str(value) if value is not None else ""
        for key, value in raw_entries.items()
    }
    version = str(data.get("version") or "")
    layer = CodebookLayer(
        layer_id=layer_id,
        path=str(path),
        version=version,
        entries=entries,
        raw_keys=tuple(entries.keys()),
    )
    fingerprint(layer)
    return CodebookLayer(
        layer_id=layer.layer_id,
        path=layer.path,
        version=layer.version,
        fingerprint=fingerprint(layer),
        entries=layer.entries,
        raw_keys=layer.raw_keys,
    )


def effective_view(
    layers: list[CodebookLayer],
    *,
    layer_order: list[str] | None = None,
) -> EffectiveView:
    """Merge layers into an effective view with per-value origin.

    ``layer_order`` is the operator-declared precedence (first wins). When
    omitted, the order in ``layers`` is used and documented as such.
    """
    if layer_order:
        by_id = {layer.layer_id: layer for layer in layers}
        ordered = [by_id[layer_id] for layer_id in layer_order if layer_id in by_id]
        # Append any layers not named in the order (still visible, marked last).
        ordered.extend(layer for layer in layers if layer.layer_id not in by_id)
    else:
        ordered = list(layers)

    seen: dict[str, str] = {}
    conflicts: dict[str, list[str]] = {}
    order: list[str] = []
    for layer in ordered:
        for key, value in layer.entries.items():
            if key not in seen:
                seen[key] = value
                order.append(key)
                conflicts.setdefault(key, [])
            elif seen[key] != value:
                if layer.layer_id not in conflicts[key]:
                    conflicts[key].append(layer.layer_id)
    values = tuple(
        EffectiveValue(
            key=key,
            value=seen[key],
            origin_layer=next(
                layer.layer_id for layer in ordered if key in layer.entries
            ),
            conflicting_layers=tuple(dict.fromkeys(conflicts[key])),
        )
        for key in order
    )
    return EffectiveView(values=values)


def layer_diff(before: CodebookLayer, after: CodebookLayer) -> LayerDiff:
    keys = set(before.entries) | set(after.entries)
    added = tuple(sorted(keys - set(before.entries)))
    removed = tuple(sorted(keys - set(after.entries)))
    changed = tuple(
        (key, before.entries[key], after.entries[key])
        for key in sorted(keys & set(before.entries) & set(after.entries))
        if before.entries[key] != after.entries[key]
    )
    return LayerDiff(
        layer_id=after.layer_id,
        added=added,
        removed=removed,
        changed=changed,
    )


def _iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class ProposalLedger:
    """Append-only, actor-tracked review ledger for codebook proposals."""

    def __init__(self, root: Path, *, now: Any | None = None) -> None:
        self.root = Path(root)
        self.path = self.root / "proposals.jsonl"
        self._now = now or _iso_now

    def _stamp(self) -> str:
        return self._now() if callable(self._now) else self._now

    def propose(
        self,
        *,
        layer_id: str,
        actor: str,
        reason: str,
        diff_dict: dict[str, Any],
    ) -> Proposal:
        validate_layer_id(layer_id)
        stamp = self._stamp()
        counter = len(self.list())
        proposal_id = f"prop-{counter + 1}-{hashlib.sha256(f'{actor}:{stamp}'.encode()).hexdigest()[:6]}"
        proposal = Proposal(
            proposal_id=proposal_id,
            layer_id=layer_id,
            actor=actor,
            reason=reason,
            diff=diff_dict,
            status="draft",
            created_at=stamp,
            updated_at=stamp,
        )
        self._append(proposal)
        return proposal

    def list(self) -> list[Proposal]:
        if not self.path.exists():
            return []
        out: list[Proposal] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CodebookError(f"corrupt proposal ledger {self.path}: {exc}") from exc
            proposal = Proposal(
                proposal_id=data["proposal_id"],
                layer_id=data["layer_id"],
                actor=data["actor"],
                reason=data["reason"],
                diff=data["diff"],
                status=data["status"],
                created_at=data["created_at"],
                updated_at=data.get("updated_at", data["created_at"]),
            )
            out.append(proposal)
        return out

    def get(self, proposal_id: str) -> Proposal | None:
        return next((p for p in self.list() if p.proposal_id == proposal_id), None)

    def advance(
        self,
        proposal_id: str,
        *,
        actor: str,
        new_status: Literal["draft", "reviewed", "approved", "rejected"],
    ) -> Proposal:
        proposal = self.get(proposal_id)
        if proposal is None:
            raise CodebookError(f"proposal {proposal_id!r} not found")
        allowed = {
            "draft": ("reviewed", "rejected"),
            "reviewed": ("approved", "rejected"),
            "approved": ("applied",),
            "rejected": (),
            "applied": (),
        }
        if new_status not in allowed[proposal.status]:
            raise CodebookError(
                f"cannot advance proposal {proposal_id} from {proposal.status} "
                f"to {new_status}"
            )
        updated = Proposal(
            proposal_id=proposal.proposal_id,
            layer_id=proposal.layer_id,
            actor=proposal.actor,
            reason=proposal.reason,
            diff=proposal.diff,
            status=new_status,
            created_at=proposal.created_at,
            updated_at=self._stamp(),
        )
        rows = []
        found = False
        for existing in self.list():
            if existing.proposal_id == proposal_id:
                rows.append(updated)
                found = True
            else:
                rows.append(existing)
        if not found:  # pragma: no cover - get() above guarantees existence
            raise CodebookError(f"proposal {proposal_id!r} vanished while writing")
        self._rewrite(rows)
        return updated

    def mark_applied(self, proposal_id: str, *, actor: str) -> Proposal:
        return self.advance(proposal_id, actor=actor, new_status="applied")

    def _append(self, proposal: Proposal) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(proposal.to_line() + "\n")

    def _rewrite(self, proposals: list[Proposal]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.root), suffix=".tmp")
        try:
            with open(fd, "w", encoding="utf-8") as handle:
                for proposal in proposals:
                    handle.write(proposal.to_line() + "\n")
            shutil.move(tmp, self.path)
        finally:
            if Path(tmp).exists():
                Path(tmp).unlink()