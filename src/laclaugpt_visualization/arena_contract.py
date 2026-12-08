"""Arena vocabulary and the fail-closed publication boundary for AI26 (#444, parent #214).

The umbrella contract `schemas/ai26_arena_v1.json` (v1.0.0) is the single source of the arena vocabulary:
Collection samples with it, Analysis interprets with it, and Visualization **renders what is stored** without
deriving an arena from an author, a platform or a hashtag. This module is that rendering layer.

Two things it deliberately does not do:

* It never *assigns* an arena. If the stored value is missing, unrecognised or contradictory, the result is
  ``unknown`` — which is a real category that is counted separately, not a gap to be filled by guessing.
* It never merges the five dimensions. ``arena``, ``geography``, ``language``, ``actor_type`` and
  ``ai_relevance`` are returned as separate fields because none of them implies another: a Finnish
  parliamentary speech is parliamentary, Finnish, a role-holder and AI-relevant, and each of those is a
  separate claim that needs its own evidence.

The publication boundary is fail-closed. A record whose arena is grassroots, or unknown, has its identifying
fields withheld from a public view unless the record carries explicit evidence of a public role. "No evidence
of a public role" and "evidence of no public role" are different things, and only the second may publish.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

#: Canonical ids as Collection stores them and Analysis normalises to. The contract's singular
#: ``elite`` is a documented alias of this plural id (see ``cross_module.collection`` in the schema).
CANONICAL_ARENAS: tuple[str, ...] = ("elites", "grassroots", "parliamentary")

#: Contract-declared alias. Kept here so a legacy record renders under the right label instead of
#: silently becoming ``unknown``.
LEGACY_ARENA_ALIASES: dict[str, str] = {"elite": "elites"}

UNKNOWN_ARENA = "unknown"

#: Arenas whose members may be ordinary private individuals.
RESTRICTED_ARENAS = frozenset({"grassroots", UNKNOWN_ARENA})

#: Human labels for display. Stable strings, not localised at this layer.
DISPLAY_LABELS: dict[str, str] = {
    "elites": "Elites",
    "parliamentary": "Parliamentary",
    "grassroots": "Grassroots",
    UNKNOWN_ARENA: "Unknown",
}

#: Fields that identify a person or a post. Withheld from a public projection when the record fails the
#: boundary. Quotation-bearing and evidence-bearing fields are included because a searchable quotation is
#: a re-identification route.
IDENTIFYING_FIELDS: tuple[str, ...] = (
    "source_url",
    "url",
    "source_author",
    "actor_name",
    "source_name",
    "handle",
    "author_handle",
    "content_title",
    "title",
    "text",
    "content_text",
    "quote",
    "quotes",
    "excerpt",
)

#: Where arenas may be stored, in precedence order. Mirrors the Analysis reader.
_ARENA_PATHS: tuple[tuple[str, ...], ...] = (
    ("arena",),
    ("arenas",),
    ("source", "arena"),
    ("source", "arenas"),
    ("metadata", "arena"),
    ("metadata", "arenas"),
)

#: Actor kinds that may carry a public role *only if* the record also evidences the role.
_PUBLIC_ROLE_MARKERS = frozenset(
    {
        "politician",
        "official",
        "civil_servant",
        "party",
        "institution",
        "university",
        "media",
        "organisation",
    }
)


def _text(value: Any) -> str | None:
    if isinstance(value, str):
        text = value.strip().casefold()
        return text or None
    return None


def normalise_arena(value: Any) -> str:
    """Map one stored arena value onto the contract vocabulary.

    Unrecognised input becomes ``unknown`` rather than being passed through, so a typo in a collector
    cannot invent a fourth arena that later reads as a finding.
    """
    text = _text(value)
    if text is None:
        return UNKNOWN_ARENA
    text = LEGACY_ARENA_ALIASES.get(text, text)
    return text if text in CANONICAL_ARENAS else UNKNOWN_ARENA


def arena_set(record: Mapping[str, Any] | Any) -> tuple[str, ...]:
    """Every arena a record is stored under, normalised and de-duplicated.

    A record legitimately carries several arenas — a researcher speaking at a parliamentary hearing is
    both — so this returns a tuple, in canonical order for stable rendering.
    """
    if not isinstance(record, Mapping):
        return (UNKNOWN_ARENA,)
    found: set[str] = set()
    for path in _ARENA_PATHS:
        raw: Any = record
        for key in path:
            raw = raw.get(key) if isinstance(raw, Mapping) else None
        if isinstance(raw, str):
            found.add(normalise_arena(raw))
        elif isinstance(raw, (list, tuple, set)):
            found.update(normalise_arena(item) for item in raw)
    if not found:
        return (UNKNOWN_ARENA,)
    return tuple(arena for arena in CANONICAL_ARENAS if arena in found) + tuple(
        sorted(found - set(CANONICAL_ARENAS))
    )


def display_labels(record: Mapping[str, Any] | Any) -> list[str]:
    """Human labels for a record's arenas, in canonical order."""
    return [DISPLAY_LABELS.get(arena, "Unknown") for arena in arena_set(record)]


def dimensions(record: Mapping[str, Any] | Any) -> dict[str, Any]:
    """The five contract dimensions, kept apart and never inferred from one another.

    Returns what is stored. A missing dimension stays ``None`` — it is not filled from the arena, the
    platform or the author, because that is how a sampling decision becomes an analytical claim.
    """
    if not isinstance(record, Mapping):
        return {
            "arena": [UNKNOWN_ARENA],
            "geography": None,
            "language": None,
            "actor_type": None,
            "ai_relevance": None,
        }
    source = record.get("source") if isinstance(record.get("source"), Mapping) else {}
    metadata = record.get("metadata") if isinstance(record.get("metadata"), Mapping) else {}

    def first(*candidates: Any) -> Any:
        for value in candidates:
            if value not in (None, ""):
                return value
        return None

    return {
        "arena": list(arena_set(record)),
        "geography": first(record.get("geography"), source.get("geography"), record.get("country")),
        "language": first(
            record.get("language"), source.get("language"), record.get("source_language")
        ),
        "actor_type": first(record.get("actor_type"), source.get("actor_type")),
        "ai_relevance": first(
            record.get("ai_relevance"), record.get("relevance"), metadata.get("ai_relevance")
        ),
    }


def public_role_evidence(record: Mapping[str, Any] | Any) -> bool:
    """Whether the record carries *evidence* that its author acted in a public role.

    Only an explicit ``public_role_evidence: true`` flag counts, and only in the record or its
    ``source`` block. A declared ``actor_type``, a verified-looking display name, a platform badge or a
    follower count are not evidence and are not read here: the flag is the one thing a collector cannot
    set by accident, and treating a label as its own proof is how a sampling rule becomes a claim.
    """
    if not isinstance(record, Mapping):
        return False
    source = record.get("source")
    containers = [record, source] if isinstance(source, Mapping) else [record]
    return any(container.get("public_role_evidence") is True for container in containers)


def privacy_reason(record: Mapping[str, Any] | Any) -> str | None:
    """Why a record may not be published with identity, or ``None`` if it may.

    Fail-closed: grassroots and unknown records are withheld unless public-role evidence exists. The
    reason string is what a UI shows instead of the removed fields, so a blank cell is never mistaken
    for "no data".
    """
    arenas = set(arena_set(record))
    if arenas == {UNKNOWN_ARENA}:
        return "unknown_arena"
    if arenas & RESTRICTED_ARENAS and not public_role_evidence(record):
        return "grassroots_participant"
    return None


def public_projection(record: Mapping[str, Any] | Any) -> dict[str, Any]:
    """A row safe for a public view or export.

    Identifying fields are removed outright rather than blanked, and the reason is recorded. Non-identifying
    analytical fields are retained so the public dashboard can still show what the corpus says — the point of
    the boundary is to protect people, not to make the data useless.
    """
    if not isinstance(record, Mapping):
        return {
            "arena": [UNKNOWN_ARENA],
            "arena_labels": ["Unknown"],
            "withheld": "unreadable_record",
        }
    reason = privacy_reason(record)
    base = dimensions(record)
    base["arena_labels"] = display_labels(record)
    if reason is None:
        return {**record, **base, "withheld": None}

    projected = {
        key: value
        for key, value in record.items()
        if key not in IDENTIFYING_FIELDS and key != "source"
    }
    projected.update(base)
    projected["withheld"] = reason
    return projected
