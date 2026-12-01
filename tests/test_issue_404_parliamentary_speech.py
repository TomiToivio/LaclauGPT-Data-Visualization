"""Fixture-driven checks for parliamentary speech display (#404).

The fixtures are synthetic and hand-written: no runtime data is activated by these tests, and the
collection repository's live corpus is never read here. What is asserted is the display contract —
what a reader is told, and what the record refuses to claim.
"""

from __future__ import annotations

from typing import Any

import pytest

from laclaugpt_visualization.parliamentary_speech import (
    CAUTION_KEYWORD_CONTEXT,
    CAUTION_MACHINE_TRANSLATION,
    CAUTION_NO_REPLY_EDGE,
    CAUTION_PARTY_UNVERIFIED,
    CAUTION_URN_NOT_LINK,
    is_parliamentary_speech,
    speech_view,
    to_markdown,
)


def speech_record(**overrides: Any) -> dict[str, Any]:
    """A complete, unremarkable parliamentary speech, as the collector writes one."""
    metadata: dict[str, Any] = {
        "speech_id": "PUH 42/2026 vp",
        "speaker_id": "FI-Eduskunta:1234",
        "speaker_name": "Aino Esimerkki",
        "speaker_role": "Member of Parliament",
        "party_descriptor": "vas",
        "parliamentary_group": "vas",
        "party_candidate": {
            "english": "Left Alliance (Finland)",
            "finnish": "Vasemmistoliitto",
            "status": "speech_descriptor_unverified",
        },
        "display_clock": "14:05",
        "minutes": "PTK 42/2026 vp",
        "approval_status": "Hyväksytty",
        "genre": "Eduskuntakeskustelu",
        "session": "2026",
        "session_year": "2026",
        "plenary_number": "42",
        "matter": {"fi": {"nimeketeksti": "Hallituksen esitys laiksi tekoälystä"}},
        "agenda": "1",
        "document_references": ["HE 12/2026 vp"],
        "chair_utterance": "Puheenjohtaja: Kiitos, seuraava puhuja.",
        "explicit_reply_target": None,
        "keyword_selected": True,
        "official_permalink": None,
        "api_url": "https://api.eduskunta.fi/api/v1/search/quick-search",
        "query": "tekoäly",
        "content_revision": "abc123",
        "text_completeness": "full_text",
        "translation_status": "pending",
        "debate_context_status": "keyword_matches_only",
    }
    metadata.update(overrides.pop("metadata", {}))
    record: dict[str, Any] = {
        "document_id": "PUH 42/2026 vp",
        "source": {
            "source_url": "urn:fi:eduskunta:speech:PUH%2042%2F2026%20vp",
            "author": "Aino Esimerkki",
            "raw_metadata": metadata,
        },
        "content": {
            "text": "Arvoisa puhemies, tekoälyä koskeva laki tarvitsee valvontaa.",
            "language": "fi",
            "title": "Hallituksen esitys laiksi tekoälystä",
        },
        "analysis": {"evidence": [{"quote": "tekoälyä koskeva laki", "start": 22, "end": 40}]},
    }
    record.update(overrides)
    return record


def test_a_speech_is_recognised_by_its_metadata_not_by_its_url():
    assert is_parliamentary_speech(speech_record())
    assert not is_parliamentary_speech(
        {"source": {"source_url": "https://example.invalid/post", "raw_metadata": {}}}
    )


def test_a_non_speech_record_returns_no_view_rather_than_empty_speech_fields():
    assert speech_view({"source": {"raw_metadata": {}}, "content": {"text": "x"}}) is None


def test_the_urn_is_identity_and_is_never_offered_as_a_link():
    view = speech_view(speech_record())
    assert view is not None

    assert view.urn.startswith("urn:fi:eduskunta:speech:")
    assert view.has_verified_source_link is False
    assert view.source_link == ""
    assert CAUTION_URN_NOT_LINK in view.cautions
    markdown = to_markdown(view)
    assert "Verified source" not in markdown
    # The URN appears as identity text, never inside a markdown link.
    assert "](urn:" not in markdown and "[urn:" not in markdown


def test_a_verified_permalink_is_shown_when_the_record_actually_has_one():
    view = speech_record(
        metadata={"official_permalink": "https://www.eduskunta.fi/transcript/PUH-42"}
    )

    parsed = speech_view(view)
    assert parsed is not None
    assert parsed.has_verified_source_link is True
    assert parsed.source_link == "https://www.eduskunta.fi/transcript/PUH-42"
    assert "Verified source: https://www.eduskunta.fi/transcript/PUH-42" in to_markdown(parsed)


def test_a_urn_in_the_permalink_field_is_not_treated_as_a_link():
    parsed = speech_view(
        speech_record(metadata={"official_permalink": "urn:fi:eduskunta:speech:1"})
    )
    assert parsed is not None
    assert parsed.has_verified_source_link is False
    assert parsed.source_link == ""


def test_the_party_is_displayed_but_marked_unverified():
    view = speech_view(speech_record())
    assert view is not None and view.speaker.party is not None
    party = view.speaker.party

    assert party.english == "Left Alliance (Finland)"
    assert party.finnish == "Vasemmistoliitto"
    assert party.verified is False
    assert CAUTION_PARTY_UNVERIFIED in view.cautions
    assert "unverified" in to_markdown(view)


def test_a_party_the_record_marks_verified_is_not_labelled_unverified():
    parsed = speech_view(
        speech_record(
            metadata={"party_candidate": {"english": "Green League", "status": "official_register"}}
        )
    )
    assert parsed is not None and parsed.speaker.party is not None
    assert parsed.speaker.party.verified is True
    assert CAUTION_PARTY_UNVERIFIED not in parsed.cautions


def test_a_missing_party_is_absent_rather_than_guessed_from_the_group():
    parsed = speech_view(speech_record(metadata={"party_candidate": None}))
    assert parsed is not None

    assert parsed.speaker.party is None
    assert "vas" in parsed.speaker.parliamentary_group  # the group is known
    assert "party:" not in to_markdown(parsed)


def test_the_chair_utterance_is_kept_out_of_the_speech():
    view = speech_view(speech_record())
    assert view is not None

    assert view.chair_utterance.startswith("Puheenjohtaja:")
    assert "Puheenjohtaja" not in view.original_text
    markdown = to_markdown(view)
    assert "Chair's utterance (context, not the speech)" in markdown


def test_original_and_translation_are_one_speech_and_evidence_addresses_the_original():
    parsed = speech_view(
        speech_record(
            intermediate={
                "translations": [
                    {
                        "id": "content_translation",
                        "text": "Mr Speaker, the AI act needs oversight.",
                        "language": "en",
                        "provider": "ollama:gemma4",
                    }
                ]
            }
        )
    )
    assert parsed is not None

    assert parsed.original_language == "fi"
    assert parsed.translation_language == "en"
    assert parsed.translation_provider == "ollama:gemma4"
    assert len(parsed.evidence_spans) == 1
    assert parsed.evidence_spans[0]["quote"] == "tekoälyä koskeva laki"
    assert CAUTION_MACHINE_TRANSLATION in parsed.cautions

    markdown = to_markdown(parsed)
    assert "**Original**" in markdown and "**Machine translation (en, ollama:gemma4)**" in markdown


def test_an_untranslated_speech_is_not_filled_with_the_original_text():
    parsed = speech_view(speech_record())
    assert parsed is not None

    assert parsed.translation_text == ""
    assert CAUTION_MACHINE_TRANSLATION not in parsed.cautions
    assert "Machine translation" not in to_markdown(parsed)


def test_keyword_context_and_missing_reply_edges_are_stated_not_implied():
    view = speech_view(speech_record())
    assert view is not None

    assert CAUTION_KEYWORD_CONTEXT in view.cautions
    assert CAUTION_NO_REPLY_EDGE in view.cautions
    assert view.provenance["debate_context_status"] == "keyword_matches_only"


def test_a_verified_debate_context_does_not_carry_the_keyword_caution():
    parsed = speech_view(
        speech_record(
            metadata={
                "debate_context_status": "verified_debate_context",
                "explicit_reply_target": "PUH 41/2026 vp",
            }
        )
    )
    assert parsed is not None

    assert CAUTION_KEYWORD_CONTEXT not in parsed.cautions
    assert CAUTION_NO_REPLY_EDGE not in parsed.cautions


def test_identity_dates_matter_and_agenda_are_all_rendered():
    view = speech_view(speech_record(metadata={"date": "2026-11-20"}))
    assert view is not None
    markdown = to_markdown(view)

    for expected in (
        "Aino Esimerkki",
        "Member of Parliament",
        "urn:fi:eduskunta:speech:PUH%2042%2F2026%20vp",
        "2026-11-20",
        "plenary 42",
        "Hallituksen esitys laiksi tekoälystä",
        "agenda 1",
    ):
        assert expected in markdown


def test_the_view_is_a_snapshot_and_does_not_mutate_the_record():
    record = speech_record()
    before = repr(record)

    speech_view(record)

    assert repr(record) == before


@pytest.mark.parametrize("field", ["speech_id", "speaker_name", "parliamentary_group"])
def test_any_missing_marker_means_the_record_is_not_claimed_as_a_speech(field: str):
    record = speech_record(metadata={field: None})

    assert is_parliamentary_speech(record) is False
    assert speech_view(record) is None
