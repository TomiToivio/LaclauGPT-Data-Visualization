"""A reload must not orphan submitted research requests (#384).

The chat UI keeps its conversation in `st.session_state`, which dies with the browser session. A
researcher who closes the tab loses the conversation id and every request id with it — the work
continues upstream and becomes unreachable, which is the defect these tests pin.

The rules: the conversation id and request ids are validated, a re-submitted request id is not
duplicated (upstream deduplicates by it), a result can only attach to a request this conversation
actually submitted, the payload is AI26-only, and the optional file is private (0600).
"""

from __future__ import annotations

import json
import stat

import pytest

from laclaugpt_visualization.research_conversation import (
    CONVERSATION_FILE_ENV,
    MAX_TURNS,
    Conversation,
    ConversationError,
    configured_path,
    load_conversation,
    save_conversation,
)

CID = "a" * 32
RID = "b" * 32
OTHER = "c" * 32


def _conversation() -> Conversation:
    return Conversation(conversation_id=CID)


def test_a_conversation_id_must_be_lowercase_hex_of_32():
    for bad in ("", "A" * 32, "b" * 31, "z" * 32, None):
        with pytest.raises(ConversationError):
            Conversation(conversation_id=bad)


def test_a_submitted_question_is_recorded_once_per_request_id():
    conversation = _conversation()
    first = conversation.add(RID, "Mitä tekoälystä sanotaan?")
    again = conversation.add(RID, "same question, same id")

    assert first is again
    assert len(conversation) == 1


def test_a_request_id_must_be_lowercase_hex_too():
    with pytest.raises(ConversationError):
        _conversation().add("not-an-id", "q")


def test_pending_is_what_a_reload_should_offer_to_recheck():
    conversation = _conversation()
    conversation.add(RID, "first")
    conversation.add(OTHER, "second")
    conversation.record(RID, {"status": "answered", "answer": "text"})

    pending = conversation.pending()

    assert [turn.request_id for turn in pending] == [OTHER]
    assert conversation.turns[0].status == "answered"


def test_a_result_cannot_attach_to_a_request_never_submitted():
    with pytest.raises(ConversationError):
        _conversation().record(RID, {"status": "answered"})


def test_the_turn_cap_is_bounded_and_keeps_the_newest():
    conversation = _conversation()
    for index in range(MAX_TURNS + 5):
        request_id = f"{index:032x}"
        conversation.add(request_id, f"question {index}")

    assert len(conversation) == MAX_TURNS
    assert conversation.turns[-1].question == f"question {MAX_TURNS + 4}"


def test_round_trip_preserves_the_request_ids_a_retry_needs():
    conversation = _conversation()
    conversation.add(RID, "question")
    conversation.record(RID, {"status": "queued"})

    restored = Conversation.from_dict(json.loads(json.dumps(conversation.to_dict())))

    assert restored.conversation_id == CID
    assert [turn.request_id for turn in restored.turns] == [RID]
    assert restored.turns[0].result == {"status": "queued"}


def test_a_stored_payload_for_another_project_is_refused():
    payload = _conversation().to_dict()
    payload["project_id"] = "ep24"
    with pytest.raises(ConversationError, match="AI26"):
        Conversation.from_dict(payload)


@pytest.mark.parametrize(
    "payload",
    [
        "not an object",
        {"project_id": "ai26", "conversation_id": "short", "turns": []},
        {"project_id": "ai26", "conversation_id": CID, "turns": [{"request_id": "x"}]},
        {"project_id": "ai26", "conversation_id": CID, "turns": [{"request_id": RID}]},
        {"project_id": "ai26", "conversation_id": CID, "turns": "nope"},
    ],
)
def test_a_malformed_payload_is_refused_not_partially_restored(payload):
    with pytest.raises(ConversationError):
        Conversation.from_dict(payload)


def test_saving_writes_a_private_file_and_loading_returns_it(tmp_path):
    conversation = _conversation()
    conversation.add(RID, "question")
    path = tmp_path / "private" / "conversation.json"

    written = save_conversation(conversation, path)
    mode = stat.S_IMODE(written.stat().st_mode)

    assert mode == 0o600, f"stored conversation must be private, got {oct(mode)}"
    assert load_conversation(written).conversation_id == CID


def test_a_missing_file_is_not_an_error(tmp_path):
    assert load_conversation(tmp_path / "absent.json") is None


def test_an_unreadable_file_is_an_error_not_a_silent_fresh_start(tmp_path):
    path = tmp_path / "conversation.json"
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(ConversationError, match="unreadable"):
        load_conversation(path)


def test_persistence_is_opt_in():
    assert configured_path({}) is None
    assert configured_path({CONVERSATION_FILE_ENV: "   "}) is None
    assert configured_path({CONVERSATION_FILE_ENV: "/tmp/c.json"}) is not None
