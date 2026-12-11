"""Read the shared codebook (format version 1) — issue #222.

Visualization must display the label the other modules use, in the language the reader selected, for the
same stable id. This module is the Visualization side of that contract: a reader, not an interpreter.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

FORMAT_VERSION = "1"
ARENAS = ("elites", "parliamentary", "grassroots")
LANGS = ("english", "finnish")


@dataclass(frozen=True)
class Entry:
    id: str
    kind: str
    blocks: Mapping[str, Mapping[str, Any]]

    def label(self, lang: str = "english") -> str:
        block = self.blocks.get(lang) or {}
        return str(block.get("label") or block.get("signified") or self.id)

    def definition(self, lang: str = "english") -> str:
        block = self.blocks.get(lang) or {}
        return str(block.get("definition") or "")


@dataclass(frozen=True)
class CanonicalCodebook:
    codebook_id: str
    version: str
    arenas: tuple[str, ...]
    pause_other_arenas: bool
    entries: Mapping[str, Entry]

    def label(self, entry_id: str, lang: str = "english") -> str:
        entry = self.entries.get(entry_id)
        return entry.label(lang) if entry else entry_id

    def definition(self, entry_id: str, lang: str = "english") -> str:
        entry = self.entries.get(entry_id)
        return entry.definition(lang) if entry else ""

    def arena_active(self, arena: Any) -> bool:
        if not self.pause_other_arenas:
            return True
        return str(arena or "").strip() in self.arenas


def load_codebook(path: str | Path) -> CanonicalCodebook:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, Mapping):
        raise TypeError(f"{path}: codebook must be a mapping")
    if str(data.get("format_version")) != FORMAT_VERSION:
        raise ValueError(f"{path}: unsupported codebook format {data.get('format_version')!r}")
    entries: dict[str, Entry] = {}
    for raw in data.get("entries") or []:
        if not isinstance(raw, Mapping):
            raise TypeError(f"{path}: every entry must be a mapping")
        entry_id = str(raw.get("id") or "")
        if not entry_id:
            raise ValueError(f"{path}: entry without id")
        if entry_id in entries:
            raise ValueError(f"{path}: duplicate id {entry_id!r}")
        blocks: dict[str, Mapping[str, Any]] = {
            lang: raw[lang] for lang in LANGS if isinstance(raw.get(lang), Mapping)
        }
        entries[entry_id] = Entry(id=entry_id, kind=str(raw.get("kind") or ""), blocks=blocks)
    scope = data.get("scope") or {}
    arenas = scope.get("arenas") or list(ARENAS)
    unknown = [a for a in arenas if a not in ARENAS]
    if unknown:
        raise ValueError(f"{path}: unknown arena(s) {unknown}")
    return CanonicalCodebook(
        codebook_id=str(data.get("codebook_id") or ""),
        version=str(data.get("version") or ""),
        arenas=tuple(str(a) for a in arenas),
        pause_other_arenas=bool(scope.get("pause_other_arenas", True)),
        entries=entries,
    )


def annotation_label(
    annotation: Mapping[str, Any], book: CanonicalCodebook, lang: str = "english"
) -> str:
    """Label for a Phase 1 annotation, with the codebook that produced it.

    A displayed annotation must be traceable to the vocabulary version that coded it, otherwise two
    dashboards can show the same id with different meanings and no way to tell which is which (#222).
    """
    entry_id = str(annotation.get("entry_id") or annotation.get("concept_id") or "")
    return f"{book.label(entry_id, lang)} ({book.codebook_id} {book.version})"
