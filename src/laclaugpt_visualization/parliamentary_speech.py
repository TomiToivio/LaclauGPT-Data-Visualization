"""Parliamentary speech cards: identity, provenance and what must not be inferred (#404).

A parliamentary speech is not a social-media post. Its identity is an official URN rather than a
URL, its speaker carries a role and a parliamentary group, and the party label comes from a
speech descriptor that the collector explicitly marks **unverified**. This module turns such a
record into one display-ready structure, so the dashboard and the exports cannot each invent their
own reading of the same metadata.

Four rules are encoded here, and each one exists because the alternative would mislead a reader:

1. **The URN is identity, not a link.** ``urn:fi:eduskunta:speech:PUH 123/2026`` is shown as text.
   A clickable "source" is offered only when the record carries a real, verified permalink.
2. **A party derived from a speech descriptor is unverified.** It is displayed, labelled, and never
   used to infer agreement, replies or ideology.
3. **The chair's utterance is context, not the speech.** It is kept in its own field.
4. **Original text and machine translation are one speech.** The evidence spans always address the
   original language; the translation is shown beside it and labelled with its provenance.

Nothing here decides what a speech means. It decides what may be claimed about the speech.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

#: Metadata keys the Eduskunta collector writes (#558). Their presence identifies a speech record;
#: a record without them is not a parliamentary speech and is left alone.
SPEECH_MARKERS = ("speech_id", "speaker_name", "parliamentary_group")

#: The collector's own marking for a party inferred from the speech descriptor.
UNVERIFIED_STATUS = "speech_descriptor_unverified"

#: Cautions every card carries. They are stable strings so a test can assert them.
CAUTION_PARTY_UNVERIFIED = "Party is derived from the speech descriptor and is unverified."
CAUTION_URN_NOT_LINK = "The URN is the speech's identity, not a link to a transcript."
CAUTION_KEYWORD_CONTEXT = (
    "Debate context comes from keyword matching, not a complete debate record."
)
CAUTION_NO_REPLY_EDGE = (
    "No explicit reply target is recorded; do not infer replies from adjacency or party."
)
CAUTION_MACHINE_TRANSLATION = (
    "The English text is machine translation; evidence spans address the original."
)


@dataclass(frozen=True)
class PartyView:
    """A party label and whether the record itself claims it verified."""

    english: str = ""
    finnish: str = ""
    status: str = ""
    verified: bool = False


@dataclass(frozen=True)
class SpeakerView:
    name: str
    role: str = ""
    parliamentary_group: str = ""
    party: PartyView | None = None


@dataclass(frozen=True)
class SpeechView:
    """One speech, as a reader should see it."""

    speech_id: str
    urn: str
    is_parliamentary: bool
    speaker: SpeakerView
    date: str = ""
    session: str = ""
    session_year: str = ""
    plenary_number: str = ""
    minutes: str = ""
    display_clock: str = ""
    genre: str = ""
    approval_status: str = ""
    matter_title: str = ""
    agenda: str = ""
    document_references: list[str] = field(default_factory=list)
    original_text: str = ""
    original_language: str = "fi"
    translation_text: str = ""
    translation_language: str = ""
    translation_provider: str = ""
    evidence_spans: list[dict[str, Any]] = field(default_factory=list)
    chair_utterance: str = ""
    official_permalink: str = ""
    provenance: dict[str, str] = field(default_factory=dict)
    cautions: list[str] = field(default_factory=list)

    @property
    def has_verified_source_link(self) -> bool:
        """True only for a real permalink, never for the URN."""
        link = self.official_permalink.strip()
        return bool(link) and link.startswith(("http://", "https://"))

    @property
    def source_link(self) -> str:
        """What to show a reader as the source: a verified URL, or nothing.

        The URN is deliberately not returned here. Rendering it as a link would suggest a
        transcript exists at that address.
        """
        return self.official_permalink.strip() if self.has_verified_source_link else ""


def _metadata(record: Mapping[str, Any]) -> Mapping[str, Any]:
    source = record.get("source") or {}
    return source.get("raw_metadata") or {}


def is_parliamentary_speech(record: Mapping[str, Any]) -> bool:
    """A speech record is recognised by the metadata the collector writes, not by arena names."""
    meta = _metadata(record)
    return all(meta.get(key) for key in SPEECH_MARKERS)


def _speech_date(record: Mapping[str, Any], meta: Mapping[str, Any]) -> str:
    """When the speech was given, from the record's own timestamp fields.

    The collector sets the record timestamp to the speech's start (``aloitushetki``); a document
    that only knows when it was collected says so through ``collected_at`` instead, which is a
    different fact and is never presented as the date of the speech.
    """
    for candidate in (
        meta.get("date"),
        meta.get("speech_start"),
        record.get("timestamp"),
        (record.get("content") or {}).get("published_at"),
        (record.get("source") or {}).get("created_at"),
    ):
        text = str(candidate or "").strip()
        if text:
            return text
    return ""


def _party_view(meta: Mapping[str, Any]) -> PartyView | None:
    candidate = meta.get("party_candidate")
    if not isinstance(candidate, Mapping):
        return None
    status = str(candidate.get("status") or "")
    return PartyView(
        english=str(candidate.get("english") or ""),
        finnish=str(candidate.get("finnish") or ""),
        status=status,
        verified=bool(status) and status != UNVERIFIED_STATUS,
    )


def _translation(record: Mapping[str, Any]) -> tuple[str, str, str]:
    """The record's own machine translation, with its provenance.

    Reads ``intermediate.translations`` (the shape the analysis pipeline writes) and falls back to
    ``content.translated_text``. An absent translation is absent: it is never filled with the
    original text, which would make an untranslated speech look translated.
    """
    intermediate = record.get("intermediate") or {}
    rows = intermediate.get("translations") or []
    if isinstance(rows, list) and rows:
        row = rows[0] if isinstance(rows[0], Mapping) else {}
        text = str(row.get("text") or "")
        if text:
            return text, str(row.get("language") or "en"), str(row.get("provider") or "")
    content = record.get("content") or {}
    text = str(content.get("translated_text") or "")
    if text:
        return text, "en", ""
    return "", "", ""


def _evidence_spans(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Evidence that addresses the original text, as the analysis stored it.

    Spans are passed through unchanged; this module does not remap offsets onto a translation.
    """
    analysis = record.get("analysis") or {}
    spans: list[dict[str, Any]] = []
    for key in ("evidence", "spans"):
        value = analysis.get(key)
        if isinstance(value, list):
            spans.extend(dict(item) for item in value if isinstance(item, Mapping))
    return spans


def _cautions(meta: Mapping[str, Any], party: PartyView | None, translation: str) -> list[str]:
    cautions = [CAUTION_URN_NOT_LINK]
    if party is not None and not party.verified:
        cautions.append(CAUTION_PARTY_UNVERIFIED)
    if str(meta.get("debate_context_status") or "") != "verified_debate_context":
        cautions.append(CAUTION_KEYWORD_CONTEXT)
    if not meta.get("explicit_reply_target"):
        cautions.append(CAUTION_NO_REPLY_EDGE)
    if translation:
        cautions.append(CAUTION_MACHINE_TRANSLATION)
    return cautions


def speech_view(record: Mapping[str, Any]) -> SpeechView | None:
    """Build the display view, or ``None`` when the record is not a parliamentary speech.

    Returning ``None`` is deliberate: a caller rendering a mixed corpus must not be tempted to
    display a non-speech record with empty speech fields, which would look like missing metadata.
    """
    if not is_parliamentary_speech(record):
        return None

    meta = _metadata(record)
    content = record.get("content") or {}
    source = record.get("source") or {}
    party = _party_view(meta)
    translation, translation_language, translation_provider = _translation(record)

    references = meta.get("document_references")
    if isinstance(references, str):
        references = [references]
    elif not isinstance(references, list):
        references = []

    provenance = {
        "text_completeness": str(meta.get("text_completeness") or ""),
        "translation_status": str(meta.get("translation_status") or ""),
        "debate_context_status": str(meta.get("debate_context_status") or ""),
        "query": str(meta.get("query") or ""),
        "api_url": str(meta.get("api_url") or ""),
        "content_revision": str(meta.get("content_revision") or ""),
    }

    return SpeechView(
        speech_id=str(meta.get("speech_id") or record.get("document_id") or ""),
        urn=str(source.get("source_url") or ""),
        is_parliamentary=True,
        speaker=SpeakerView(
            name=str(meta.get("speaker_name") or source.get("author") or ""),
            role=str(meta.get("speaker_role") or ""),
            parliamentary_group=str(meta.get("parliamentary_group") or ""),
            party=party,
        ),
        date=_speech_date(record, meta),
        session=str(meta.get("session") or ""),
        session_year=str(meta.get("session_year") or ""),
        plenary_number=str(meta.get("plenary_number") or ""),
        minutes=str(meta.get("minutes") or ""),
        display_clock=str(meta.get("display_clock") or ""),
        genre=str(meta.get("genre") or ""),
        approval_status=str(meta.get("approval_status") or ""),
        matter_title=str(content.get("title") or ""),
        agenda=str(meta.get("agenda") or ""),
        document_references=[str(item) for item in references],
        original_text=str(content.get("text") or ""),
        original_language=str(content.get("language") or "fi"),
        translation_text=translation,
        translation_language=translation_language if translation else "",
        translation_provider=translation_provider,
        evidence_spans=_evidence_spans(record),
        chair_utterance=str(meta.get("chair_utterance") or ""),
        official_permalink=str(meta.get("official_permalink") or ""),
        provenance={key: value for key, value in provenance.items() if value},
        cautions=_cautions(meta, party, translation),
    )


def to_markdown(view: SpeechView) -> str:
    """A plain-text rendering an export can include without inventing structure.

    The order is the order a researcher reads: who spoke, when and where, what was being decided,
    then the words, then what the record cannot establish.
    """
    party = view.speaker.party
    party_line = ""
    if party is not None:
        label = " / ".join(part for part in (party.english, party.finnish) if part)
        state = "verified" if party.verified else "unverified"
        party_line = f" (party: {label}, {state})"

    header = [
        f"### {view.speaker.name}{' — ' + view.speaker.role if view.speaker.role else ''}{party_line}",
        "",
        f"- Identity: `{view.urn}`",
        f"- Group: {view.speaker.parliamentary_group or 'not recorded'}",
        f"- Date: {view.date or 'not recorded'}"
        + (f" · plenary {view.plenary_number}" if view.plenary_number else ""),
        f"- Matter: {view.matter_title or 'not recorded'}"
        + (f" · agenda {view.agenda}" if view.agenda else ""),
    ]
    if view.source_link:
        header.append(f"- Verified source: {view.source_link}")

    body = ["", "**Original**", "", view.original_text or "(no text recorded)"]
    if view.translation_text:
        body += [
            "",
            f"**Machine translation ({view.translation_language}"
            + (f", {view.translation_provider}" if view.translation_provider else "")
            + ")**",
            "",
            view.translation_text,
        ]
    if view.chair_utterance:
        body += ["", "**Chair's utterance (context, not the speech)**", "", view.chair_utterance]

    cautions = ["", "**What this record does not establish**", ""]
    cautions += [f"- {caution}" for caution in view.cautions]
    return "\n".join(header + body + cautions)
