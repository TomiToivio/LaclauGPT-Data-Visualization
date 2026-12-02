"""Read one Eduskunta speech as a researcher needs to see it (#405).

The AI26 corpus now contains Finnish parliamentary speeches, and a dashboard that renders them like a
tweet loses exactly what makes them citable: who spoke, for which group, in which debate, on which
matter, in which language — and which of those facts the source actually stated.

Four rules shape this module:

* **Two texts, one speech.** The Finnish original is the evidence; the English text is a translation of
  it. Counting them as two items inflates every denominator downstream, so the display says so and
  `speech_key` returns the speech identity, never a per-language identity.
* **A party is not a group, and neither is an inference.** The API reports a parliamentary group and a
  party abbreviation; they are shown side by side, labelled as recorded, and marked provisional. An
  absent affiliation is `unknown`, which is not the same as "no party".
* **No invented links.** Collection stores identifiers, not permalinks. A URL is shown only when one was
  actually recorded; otherwise the display says `not recorded` rather than assembling a plausible URL.
* **The chair is not the speaker.** The chair's procedural utterance travels beside the speech, labelled
  as the chair's, so no reader attributes it to the member.

Nothing here imports Streamlit or reads storage: these are pure transforms over one canonical row, which
makes them testable and safe to reuse in an export.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

SPEECH_PLATFORM = "eduskunta"
SPEECH_SOURCE_TYPE = "speech"

#: Fields this module is allowed to read from `raw_metadata`. A dashboard that forwards the whole map
#: eventually renders whatever a collector happens to put there, including a raw payload.
_READABLE_METADATA = (
    "speech_id",
    "speaker_person_id",
    "speaker_name",
    "speaker_role",
    "party_code",
    "group_id",
    "group_name",
    "party",
    "genre_code",
    "genre_name",
    "session",
    "session_year",
    "plenary",
    "status",
    "historical",
    "matter",
    "agenda",
    "references",
    "minutes",
    "translation",
)

#: Keys that must never reach a rendered panel or an export row.
_FORBIDDEN_KEYS = ("raw_payload", "raw_capture", "raw_ref", "api_key", "credential")


def _text(value: Any) -> str:
    return str(value or "").strip()


def speech_panel_allowed(*, demo_mode: bool) -> bool:
    """The public demo renders an approved allowlist; a speech panel is not part of it (#405)."""
    return not demo_mode


def is_speech(row: Mapping[str, Any]) -> bool:
    """True when a canonical row is an Eduskunta plenary speech rather than a social-media item."""
    platform = _text(row.get("source_platform") or row.get("platform")).casefold()
    source_type = _text(row.get("source_type")).casefold()
    if platform != SPEECH_PLATFORM:
        return False
    # `source_type` is absent on older exports; the platform is enough there, and the URN check below
    # keeps a non-speech eduskunta row from being dressed up as one.
    return source_type in ("", SPEECH_SOURCE_TYPE)


def speech_key(row: Mapping[str, Any]) -> str:
    """The stable identity of one logical speech — the URN, not the row and not the language."""
    return _text(row.get("source_url") or row.get("source_urn"))


def _raw_metadata(row: Mapping[str, Any]) -> Mapping[str, Any]:
    metadata = row.get("raw_metadata")
    return metadata if isinstance(metadata, Mapping) else {}


def _party(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """The party as recorded: a name per language, a code, and an honest absence state.

    Collection stores two shapes — a plain `{"en", "fi"}` map, and the resolved descriptor the live
    Eduskunta collector writes (`party_en`, `party_fi`, `group_key`, `resolved`). Both are read here so a
    dashboard cannot depend on which one arrived.
    """
    party = metadata.get("party")
    names: dict[str, str] = {}
    resolved = ""
    if isinstance(party, Mapping):
        names = {str(key): _text(name) for key, name in party.items() if _text(name)}
        if _text(party.get("party_en")):
            names.setdefault("en", _text(party.get("party_en")))
        if _text(party.get("party_fi")):
            names.setdefault("fi", _text(party.get("party_fi")))
        resolved = _text(party.get("resolved"))
    code = _text(metadata.get("party_code"))
    return {
        "code": code,
        "names": names,
        "display": names.get("en") or names.get("fi") or code,
        # `ps` with no resolved name is what the API gives; the display must not upgrade it silently.
        "state": "recorded" if (names or resolved.casefold() == "true") else "unknown",
        "group_key": (_text(party.get("group_key")) if isinstance(party, Mapping) else ""),
        # The mapping group -> party is a registry lookup, not something the speech asserts.
        "provisional": True,
    }


def _group(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """The parliamentary group, with the API's own identifier kept intact.

    The live API returns `PS01~PERUSSUOMALAISTEN EDUSKUNTARYHMÄ` in `group_id` and an empty
    `group_name`; the name after the `~` is the parliament's own label, so it is shown as the group name
    and the full identifier is preserved beside it.
    """
    group_id = _text(metadata.get("group_id"))
    group_name = _text(metadata.get("group_name"))
    name_source = "group_name"
    if not group_name and "~" in group_id:
        group_name = group_id.split("~", 1)[1].strip()
        name_source = "group_id"
    return {
        "id": group_id,
        "name": group_name,
        "name_source": name_source if group_name else "",
        "state": "recorded" if (group_id or group_name) else "unknown",
    }


def _permalink(metadata: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A link is returned only when one was recorded; otherwise the absence is the answer."""
    candidates: list[str] = []
    for source in (metadata.get("references"), metadata.get("minutes")):
        if isinstance(source, Mapping):
            candidates.extend(_text(value) for value in source.values())
        elif isinstance(source, (list, tuple)):
            candidates.extend(_text(value) for value in source)
        else:
            candidates.append(_text(source))
    candidates.append(_text(metadata.get("permalink")))
    for candidate in candidates:
        if candidate.startswith(("https://", "http://")):
            return {"url": candidate, "state": "recorded"}
    return {"url": "", "state": "not recorded"}


def _minutes(metadata: Mapping[str, Any]) -> dict[str, str]:
    """The plenary minutes identifiers the API recorded (`PTK 99/2025 vp`, `PR 99/2025 rd`).

    These are citation handles, not links. They are shown because a researcher quoting a speech needs the
    official document it appears in, and they are kept separate from `permalink`, which is only set when a
    URL was actually recorded.
    """
    value = metadata.get("minutes")
    if not isinstance(value, Mapping):
        return {}
    return {str(key): _text(item) for key, item in value.items() if _text(item)}


def _matter(metadata: Mapping[str, Any]) -> dict[str, Any]:
    value = metadata.get("matter")
    matter: Mapping[str, Any] = value if isinstance(value, Mapping) else {}
    return {
        "id": _text(matter.get("id")),
        "title": _text(matter.get("title")),
        "type": _text(matter.get("type")),
        # One title string means the API gave one language. Saying "bilingual" here would be a claim
        # about data the corpus does not have.
        "titles_state": "single language" if _text(matter.get("title")) else "not recorded",
    }


def _agenda(metadata: Mapping[str, Any]) -> dict[str, Any]:
    value = metadata.get("agenda")
    agenda: Mapping[str, Any] = value if isinstance(value, Mapping) else {}
    return {
        "item": _text(agenda.get("item")),
        "title": _text(agenda.get("title")),
        "titles_state": "single language" if _text(agenda.get("title")) else "not recorded",
    }


def _english(row: Mapping[str, Any], metadata: Mapping[str, Any]) -> dict[str, Any]:
    """The derived English text, or an explicit pending state — never an empty string pretending."""
    translated = _text(row.get("translated_text") or row.get("content_translated_text"))
    if translated:
        return {"text": translated, "state": "present"}
    value = metadata.get("translation")
    translation: Mapping[str, Any] = value if isinstance(value, Mapping) else {}
    state = _text(translation.get("state")).casefold()
    if state == "pending":
        return {"text": "", "state": "pending"}
    return {"text": "", "state": "not recorded"}


def _chair(metadata: Mapping[str, Any]) -> dict[str, Any] | None:
    value = metadata.get("chair")
    chair: Mapping[str, Any] = value if isinstance(value, Mapping) else {}
    text = _text(chair.get("text"))
    if not text:
        return None
    return {
        "person_id": _text(chair.get("person_id")),
        "name": _text(chair.get("name")) or "unknown chair",
        "text": text,
        # Stated once, where a renderer will read it: this utterance is not the member's speech.
        "belongs_to": "chair",
    }


def _context_only(metadata: Mapping[str, Any], spoken_at: str, window_end: str) -> dict[str, Any]:
    if metadata.get("historical"):
        return {"is_context_only": True, "reason": "flagged historical by collection"}
    if window_end and spoken_at and spoken_at > window_end:
        return {"is_context_only": True, "reason": "spoken after the configured analysis window"}
    return {"is_context_only": False, "reason": ""}


def speech_metadata(row: Mapping[str, Any], *, window_end: str = "") -> dict[str, Any] | None:
    """Everything a reader needs to cite one speech, with every uncertainty made visible.

    Returns `None` for a non-speech row, so a caller can render this panel conditionally without
    branching on platform names itself.
    """
    if not is_speech(row):
        return None
    metadata = _raw_metadata(row)
    spoken_at = _text(
        row.get("source_timestamp") or row.get("source_created_at") or row.get("created_at")
    )
    english = _english(row, metadata)

    return {
        "urn": speech_key(row),
        "permalink": _permalink(metadata, row),
        "speaker": {
            "person_id": _text(metadata.get("speaker_person_id")),
            "name": _text(metadata.get("speaker_name"))
            or _text(row.get("source_author"))
            or "unknown speaker",
            "role": _text(metadata.get("speaker_role")),
        },
        "affiliation": {
            "party": _party(metadata),
            "group": _group(metadata),
            "note": (
                "Party and parliamentary group are recorded separately; the party shown is a registry "
                "mapping of the group, not a claim the speech makes."
            ),
        },
        "spoken_at": spoken_at,
        "occasion": {
            "session": _text(metadata.get("session")),
            "session_year": _text(metadata.get("session_year")),
            "plenary": _text(metadata.get("plenary")),
            "genre": _text(metadata.get("genre_name")) or _text(metadata.get("genre_code")),
        },
        "matter": _matter(metadata),
        "agenda": _agenda(metadata),
        "official_document_ids": _minutes(metadata),
        "language": _text(row.get("source_language")) or "fi",
        "original_text": _text(row.get("source_text") or row.get("text")),
        "english": english,
        "chair": _chair(metadata),
        "context": _context_only(metadata, spoken_at, window_end),
        "counting": {
            "one_logical_speech": True,
            "note": (
                "The Finnish text and its English translation are one speech, not two items; "
                "count the URN once."
            ),
        },
        "recorded_fields": sorted(key for key in _READABLE_METADATA if key in metadata),
    }


def assert_no_raw_payload(payload: Any) -> None:
    """Guard used by the tests and by an export path: a rendered panel carries no raw capture."""
    text = repr(payload)
    for key in _FORBIDDEN_KEYS:
        if key in text:
            raise ValueError(f"speech display would leak {key!r}")
