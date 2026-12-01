"""One parliamentary speech must render as one citable source (#405).

The failure modes here are all quiet ones: a translation counted as a second item, a party inferred
from a speaker's name, a permalink assembled from an identifier, a chair's procedural remark shown as
the member's words. None of them raises; each one produces a dashboard that looks correct and a corpus
that is wrong.

The fixture is the shape Collection produces (`eduskunta.py::to_record`), so the tests exercise the
real contract rather than a convenient invention.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from laclaugpt_visualization.speech_presentation import (  # noqa: E402
    assert_no_raw_payload,
    is_speech,
    speech_key,
    speech_metadata,
    speech_panel_allowed,
)


def panel(row: dict, *, window_end: str = "") -> dict:
    """The panel for a speech row, asserted non-empty so the tests read as data access not optionals."""
    values = speech_metadata(row, window_end=window_end)
    assert values is not None
    return values


def speech_row(**overrides) -> dict:
    """A canonical AI26 row for one Eduskunta speech, as the handoff stores it."""
    row = {
        "source_platform": "eduskunta",
        "source_type": "speech",
        "source_url": "eduskunta:PUH 99/2025/5/1/3",
        "source_author": "Garedew",
        "source_language": "fi",
        "source_created_at": "2025-03-12T14:02:00+02:00",
        "source_text": "Arvoisa puhemies, tekoäly on mahdollisuus Suomen kilpailukyvylle.",
        "translated_text": "",
        "raw_metadata": {
            "speech_id": "PUH 99/2025/5/1/3",
            "speaker_person_id": "P-123",
            "speaker_name": "Garedew",
            "speaker_role": "kansanedustaja",
            "party_code": "SD01",
            "group_id": "SD01",
            "group_name": "Sosialidemokraattinen eduskuntaryhmä",
            "party": {
                "en": "Social Democratic Party of Finland",
                "fi": "Suomen Sosialidemokraattinen Puolue",
            },
            "genre_name": "Varsinainen puheenvuoro",
            "session": "2025",
            "session_year": "2025",
            "plenary": "PTK 12/2025",
            "historical": False,
            "matter": {"id": "VNS 1/2025 vp", "title": "Valtioneuvoston selonteko", "type": "VNS"},
            "agenda": {"item": "5", "title": "Tekoälyselonteko"},
            "references": [],
            "minutes": {"fi": "", "sv": ""},
            "translation": {"state": "pending", "target": "en"},
            "chair": {"person_id": "C-1", "name": "Puheenjohtaja", "text": "Seuraava puheenvuoro."},
            "raw_payload": {"api_key": "must-not-render", "body": "raw bytes"},
        },
    }
    row.update(overrides)
    return row


# ------------------------------------------------------------------------------ identity and counting

def test_a_speech_row_is_recognised_and_a_social_row_is_not() -> None:
    assert is_speech(speech_row()) is True
    assert is_speech({"source_platform": "x", "source_type": "post"}) is False


def test_the_speech_key_is_the_urn_not_the_language() -> None:
    """A translated rendering is the same speech; counting it twice inflates every denominator."""
    finnish = speech_row()
    english = speech_row(translated_text="Mr Speaker, AI is an opportunity.", source_language="en")

    assert speech_key(finnish) == speech_key(english) == "eduskunta:PUH 99/2025/5/1/3"
    assert panel(finnish)["counting"]["one_logical_speech"] is True


# ------------------------------------------------------------------------------------------ affiliation

def test_party_and_group_are_shown_separately_and_marked_provisional() -> None:
    affiliation = panel(speech_row())["affiliation"]

    assert affiliation["group"]["name"] == "Sosialidemokraattinen eduskuntaryhmä"
    assert affiliation["party"]["display"] == "Social Democratic Party of Finland"
    assert affiliation["party"]["provisional"] is True
    assert "registry mapping" in affiliation["note"]


def test_an_absent_party_is_unknown_not_inferred_from_the_name() -> None:
    row = speech_row()
    row["raw_metadata"] = {
        key: value
        for key, value in row["raw_metadata"].items()
        if key not in {"party", "party_code", "group_id", "group_name"}
    }

    affiliation = panel(row)["affiliation"]

    assert affiliation["party"]["state"] == "unknown"
    assert affiliation["party"]["display"] == ""
    assert affiliation["group"]["state"] == "unknown"


# ---------------------------------------------------------------------------------------------- links

def test_no_permalink_is_assembled_from_an_identifier() -> None:
    permalink = panel(speech_row())["permalink"]

    assert permalink == {"url": "", "state": "not recorded"}


def test_a_recorded_url_is_shown_as_recorded() -> None:
    row = speech_row()
    row["raw_metadata"]["references"] = ["https://www.eduskunta.fi/FI/vaski/Puheenvuoro/Sivut/default.aspx"]

    permalink = panel(row)["permalink"]

    assert permalink["state"] == "recorded"
    assert permalink["url"].startswith("https://www.eduskunta.fi/")


# ------------------------------------------------------------------------------------------ languages

def test_a_pending_translation_is_stated_not_hidden() -> None:
    english = panel(speech_row())["english"]

    assert english == {"text": "", "state": "pending"}


def test_a_present_translation_is_marked_derived_and_keeps_the_original() -> None:
    display = panel(speech_row(translated_text="Mr Speaker, AI is an opportunity."))

    assert display["english"]["state"] == "present"
    assert display["original_text"].startswith("Arvoisa puhemies")
    assert display["language"] == "fi"


def test_a_single_title_language_is_not_called_bilingual() -> None:
    display = panel(speech_row())

    assert display["matter"]["titles_state"] == "single language"
    assert display["agenda"]["titles_state"] == "single language"


# ---------------------------------------------------------------------------------------------- chair

def test_the_chair_utterance_is_labelled_and_kept_out_of_the_speech() -> None:
    display = panel(speech_row())

    assert display["chair"]["belongs_to"] == "chair"
    assert display["chair"]["name"] == "Puheenjohtaja"
    assert "Seuraava puheenvuoro" not in display["original_text"]


def test_no_chair_utterance_means_no_chair_block() -> None:
    row = speech_row()
    row["raw_metadata"]["chair"] = {"person_id": "", "name": "", "text": ""}

    assert panel(row)["chair"] is None


# -------------------------------------------------------------------------------------------- context

def test_a_historical_speech_is_marked_context_only() -> None:
    row = speech_row()
    row["raw_metadata"]["historical"] = True

    context = speech_metadata(row)["context"]

    assert context["is_context_only"] is True
    assert "historical" in context["reason"]


def test_a_speech_after_the_window_is_context_only() -> None:
    context = panel(speech_row(), window_end="2025-01-01T00:00:00+00:00")["context"]

    assert context["is_context_only"] is True
    assert "window" in context["reason"]


# --------------------------------------------------------------------------------------- the boundary

def test_the_display_carries_no_raw_payload() -> None:
    """The panel is rendered on a private dashboard; the raw capture is still not its business."""
    display = panel(speech_row())

    assert_no_raw_payload(display)
    assert "must-not-render" not in repr(display)
    assert "raw bytes" not in repr(display)
    assert "raw_payload" not in display["recorded_fields"]


def test_the_public_demo_stays_outside_this_panel() -> None:
    assert speech_panel_allowed(demo_mode=False) is True
    assert speech_panel_allowed(demo_mode=True) is False


@pytest.mark.parametrize("platform", ["x", "bluesky", "rss", "web"])
def test_a_non_speech_row_returns_nothing_rather_than_a_partial_panel(platform: str) -> None:
    assert speech_metadata({"source_platform": platform, "source_url": "https://example.org/a"}) is None

# ------------------------------------------------------------------- the shape the live API actually has

def live_shape_row() -> dict:
    """A row as the live collector plus DV flattening produce it (verified against the API, #405).

    The differences from the simplified fixture above are the point: `party` is a resolved descriptor,
    `group_name` is empty while `group_id` carries `NS~NAME`, the timestamp arrives as `source_timestamp`,
    and the minutes are document identifiers rather than links.
    """
    return {
        "source_platform": "eduskunta",
        "source_type": "speech",
        "source_url": "eduskunta:PUH 99/2025/5/1/3",
        "source_author": "Kaisa Garedew",
        "source_language": "fi",
        "source_timestamp": "2025-10-21T11:16:12+00:00",
        "source_text": "Arvoisa puhemies, tekoäly on mahdollisuus.",
        "raw_metadata": {
            "speech_id": "PUH 99/2025/5/1/3",
            "speaker_person_id": "1530",
            "speaker_name": "Kaisa Garedew",
            "party_code": "ps",
            "group_id": "PS01~PERUSSUOMALAISTEN EDUSKUNTARYHMÄ",
            "group_name": "",
            "party": {
                "group_id": "PS01~PERUSSUOMALAISTEN EDUSKUNTARYHMÄ",
                "group_key": "PS01",
                "raw_descriptor": "ps",
                "party_en": "Finns Party",
                "party_fi": "Perussuomalaiset",
                "resolved": "true",
            },
            "session": "2025 vp",
            "session_year": "2025",
            "plenary": "99",
            "genre_name": "Ryhmäpuheenvuoro",
            "historical": False,
            "matter": {"id": "VNS 7/2025 vp", "title": "Strateginen toimintaympäristöanalyysi", "type": "VNS"},
            "agenda": {"item": "", "title": "Strateginen toimintaympäristöanalyysi"},
            "references": [],
            "minutes": {"fi": "PTK 99/2025 vp", "sv": "PR 99/2025 rd"},
            "translation": {"state": "pending", "target": "en"},
            "chair": {"person_id": "", "name": "", "text": ""},
        },
    }


def test_the_live_party_descriptor_resolves_to_a_name() -> None:
    party = panel(live_shape_row())["affiliation"]["party"]

    assert party["display"] == "Finns Party"
    assert party["group_key"] == "PS01"
    assert party["state"] == "recorded"
    assert party["provisional"] is True


def test_the_group_name_is_taken_from_the_api_identifier_and_marked_as_such() -> None:
    group = panel(live_shape_row())["affiliation"]["group"]

    assert group["name"] == "PERUSSUOMALAISTEN EDUSKUNTARYHMÄ"
    assert group["name_source"] == "group_id"
    assert group["id"].startswith("PS01~")


def test_the_live_timestamp_field_is_read() -> None:
    assert panel(live_shape_row())["spoken_at"] == "2025-10-21T11:16:12+00:00"


def test_official_minutes_identifiers_are_shown_and_not_confused_with_a_link() -> None:
    """A researcher citing a speech needs PTK/PR; neither is a URL, so neither becomes the permalink."""
    row = panel(live_shape_row())

    assert row["official_document_ids"] == {"fi": "PTK 99/2025 vp", "sv": "PR 99/2025 rd"}
    assert row["permalink"] == {"url": "", "state": "not recorded"}


def test_an_empty_agenda_item_is_reported_as_absent_not_repaired() -> None:
    agenda = panel(live_shape_row())["agenda"]

    assert agenda["item"] == ""
    assert agenda["title"]
