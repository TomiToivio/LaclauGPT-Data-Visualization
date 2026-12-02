"""Conversation state that survives a reload, without inventing server history (#384).

The research service owns durable chat history; this module owns only what the *client* must not
lose: the conversation id and the request ids it has submitted. Today those live in
``st.session_state``, which dies with the browser session — closing the tab turns every submitted
question into an orphan whose ids the researcher can only recover if they copied them by hand.

Two rules shape the design:

* **No second history.** A turn stores the question and the last result *reference* it saw, never a
  synthesised transcript. Re-attaching asks the service for status by ``request_id``; the answer of
  record stays upstream.
* **Private by default.** Persistence is opt-in and file-based, writing mode ``0600`` in a path the
  operator configures. Nothing is written unless asked, no credential is ever part of the payload,
  and a payload that fails validation is refused rather than half-restored.

``request_id`` is preserved across a reload on purpose: a retry that minted a new id would create a
duplicate job upstream instead of deduplicating against the original.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONVERSATION_FILE_ENV = "LACLAUGPT_VIS_RESEARCH_CONVERSATION_FILE"

#: A session that grows without limit is a memory leak with a chat UI; the service keeps the rest.
MAX_TURNS = 50

_ID_LENGTH = 32
_HEX = set("0123456789abcdef")


class ConversationError(ValueError):
    """The stored conversation cannot be trusted; refuse it rather than restore half of it."""


def _is_id(value: Any) -> bool:
    return isinstance(value, str) and len(value) == _ID_LENGTH and set(value) <= _HEX


@dataclass
class Turn:
    request_id: str
    question: str
    operation: str = "research.answer"
    status: str = ""
    result: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "question": self.question,
            "operation": self.operation,
            "status": self.status,
            "result": self.result,
        }

    @classmethod
    def from_dict(cls, payload: Any) -> Turn:
        if not isinstance(payload, dict):
            raise ConversationError("a turn is not an object")
        request_id = payload.get("request_id")
        if not _is_id(request_id):
            raise ConversationError("a turn has an invalid request_id")
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            raise ConversationError("a turn has no question")
        result = payload.get("result")
        if result is not None and not isinstance(result, dict):
            raise ConversationError("a turn result is not an object")
        return cls(
            request_id=request_id,
            question=question,
            operation=str(payload.get("operation") or "research.answer"),
            status=str(payload.get("status") or ""),
            result=result,
        )


@dataclass
class Conversation:
    """The client's view of one conversation: its id and the turns it submitted."""

    conversation_id: str
    turns: list[Turn] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not _is_id(self.conversation_id):
            raise ConversationError("conversation_id must be 32 lowercase hexadecimal characters")

    # -- turns -------------------------------------------------------------------------------

    def add(self, request_id: str, question: str, *, operation: str = "research.answer") -> Turn:
        """Record a submitted question. Re-submitting the same id does not duplicate the turn."""
        if not _is_id(request_id):
            raise ConversationError("request_id must be 32 lowercase hexadecimal characters")
        for turn in self.turns:
            if turn.request_id == request_id:
                return turn
        turn = Turn(request_id=request_id, question=question, operation=operation)
        self.turns.append(turn)
        if len(self.turns) > MAX_TURNS:
            del self.turns[:-MAX_TURNS]
        return turn

    def record(self, request_id: str, result: dict[str, Any]) -> Turn:
        """Attach the latest result seen for a request. Unknown ids are refused, not invented."""
        for turn in self.turns:
            if turn.request_id == request_id:
                turn.result = result
                turn.status = str(result.get("status") or "")
                return turn
        raise ConversationError("result for a request this conversation never submitted")

    def pending(self) -> list[Turn]:
        """Turns submitted but never resolved — what a reload should offer to re-check."""
        return [turn for turn in self.turns if turn.result is None]

    def __len__(self) -> int:
        return len(self.turns)

    # -- persistence -------------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": "ai26",
            "conversation_id": self.conversation_id,
            "turns": [turn.to_dict() for turn in self.turns],
        }

    @classmethod
    def from_dict(cls, payload: Any) -> Conversation:
        if not isinstance(payload, dict):
            raise ConversationError("stored conversation is not an object")
        if payload.get("project_id") != "ai26":
            raise ConversationError("stored conversation is not AI26; refusing to restore it")
        turns = payload.get("turns") or []
        if not isinstance(turns, list):
            raise ConversationError("stored turns are not a list")
        conversation = cls(conversation_id=payload.get("conversation_id") or "")
        for item in turns:
            conversation.turns.append(Turn.from_dict(item))
        return conversation


def load_conversation(path: str | Path) -> Conversation | None:
    """Read a stored conversation, or ``None`` when the file does not exist.

    A corrupt or foreign file raises :class:`ConversationError`: silently starting a fresh
    conversation would hide the fact that pending research requests are now unreachable.
    """
    target = Path(path).expanduser()
    if not target.is_file():
        return None
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConversationError(f"stored conversation is unreadable: {type(exc).__name__}") from exc
    return Conversation.from_dict(payload)


def save_conversation(conversation: Conversation, path: str | Path) -> Path:
    """Write the conversation with mode ``0600``. Returns the path actually written."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(conversation.to_dict(), ensure_ascii=False, indent=1)
    # ``os.open`` with the mode set at creation, so the file is never briefly world-readable.
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(payload)
    return target


def configured_path(environ: dict[str, str] | None = None) -> Path | None:
    """The configured persistence path, or ``None`` when persistence was not opted into."""
    source = os.environ if environ is None else environ
    raw = (source.get(CONVERSATION_FILE_ENV) or "").strip()
    return Path(raw).expanduser() if raw else None
