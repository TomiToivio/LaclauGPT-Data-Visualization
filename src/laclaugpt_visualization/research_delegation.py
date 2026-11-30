"""Durable delegation outbox for AI26 research questions (issue #384).

The assistant may ask for evidence it does not have; it may not wait for it, and it may not imply that it
has it. This module is the client-side half of that: a small, store-agnostic outbox that turns a research
gap into a bounded `collection.discover` job with a receipt the UI can show honestly.

Rules it enforces, each because the alternative is a confident lie:

* **One open job per gap.** Asking the same gap twice returns the existing job instead of queueing a second
  crawl. Two genuinely different gaps (different topic, arena or scope) stay separate.
* **A budget, not a firehose.** A conversation may hold a few open jobs and submit a few per day; beyond
  that the UI is told so rather than silently dropping the request.
* **A deadline that is honoured.** Every job carries one; when it passes the job becomes `cancelled` with
  `reason: "deadline_passed"` — never quietly `queued` forever, never silently deleted.
* **Monotonic status.** `succeeded`, `failed` and `cancelled` are terminal; a late writer cannot resurrect a
  job and make the UI claim work is still happening.
* **Nothing here blocks.** Every call is one store operation, so the chat never waits for an agent.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

OPERATIONS = ("collection.discover",)
OPEN_STATUSES = ("queued", "running", "deferred")
TERMINAL_STATUSES = ("succeeded", "failed", "cancelled")

DEFAULT_MAX_OPEN_PER_CONVERSATION = 3
DEFAULT_MAX_PER_DAY = 10
DEFAULT_DEADLINE = timedelta(days=1)
MAX_DEADLINE = timedelta(days=7)

_WHITESPACE = re.compile(r"\s+")


def _now() -> datetime:
    return datetime.now(UTC)


class DelegationError(RuntimeError):
    """Base class: every subclass names something the user is allowed to be told."""


class InvalidDelegation(DelegationError):
    pass


class DelegationBudgetExceeded(DelegationError):
    def __init__(self, message: str, *, open_jobs: int = 0, submitted_today: int = 0) -> None:
        super().__init__(message)
        self.open_jobs = open_jobs
        self.submitted_today = submitted_today


class OutboxStore(Protocol):
    def put(self, task_id: str, document: Mapping[str, Any]) -> None: ...

    def get(self, task_id: str) -> Mapping[str, Any] | None: ...

    def list(
        self, predicate: Callable[[Mapping[str, Any]], bool] | None = None
    ) -> list[Mapping[str, Any]]: ...


class MemoryOutbox:
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, Any]] = {}

    def put(self, task_id: str, document: Mapping[str, Any]) -> None:
        self.documents[task_id] = dict(document)

    def get(self, task_id: str) -> Mapping[str, Any] | None:
        document = self.documents.get(task_id)
        return dict(document) if document else None

    def list(
        self, predicate: Callable[[Mapping[str, Any]], bool] | None = None
    ) -> list[Mapping[str, Any]]:
        rows: list[Mapping[str, Any]] = [dict(doc) for doc in self.documents.values()]
        return [row for row in rows if predicate(row)] if predicate else rows


@dataclass(frozen=True, slots=True)
class DelegationRequest:
    """A gap the answer named, bounded before it reaches the network."""

    conversation_id: str
    scope: str
    question: str
    reason: str = ""
    operation: str = "collection.discover"
    project_id: str = "ai26"
    topics: tuple[str, ...] = ()
    arena: str = ""
    limit: int = 20
    max_age_days: int = 90
    deadline: datetime | None = None

    def __post_init__(self) -> None:
        if self.operation not in OPERATIONS:
            raise InvalidDelegation(f"unsupported delegation operation: {self.operation!r}")
        if not self.question.strip():
            raise InvalidDelegation("a delegation must name the question it is trying to answer")
        if not 1 <= int(self.limit) <= 50:
            raise InvalidDelegation("limit must be between 1 and 50")
        if not 1 <= int(self.max_age_days) <= 90:
            raise InvalidDelegation("max_age_days must be between 1 and 90")
        if len(self.topics) > 10:
            raise InvalidDelegation("at most 10 topics per delegation")
        for topic in self.topics:
            if len(topic.strip()) < 2 or len(topic) > 200:
                raise InvalidDelegation(f"unusable topic: {topic!r}")

    def fingerprint(self) -> str:
        payload = {
            "project": self.project_id,
            "scope": self.scope,
            "operation": self.operation,
            "question": _WHITESPACE.sub(" ", self.question.strip().casefold()),
            "topics": sorted(_WHITESPACE.sub(" ", t.strip().casefold()) for t in self.topics),
            "arena": self.arena.casefold(),
            "limit": int(self.limit),
            "max_age_days": int(self.max_age_days),
        }
        raw = "|".join(f"{key}={payload[key]}" for key in sorted(payload))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class DelegationJob:
    task_id: str
    conversation_id: str
    scope: str
    question: str
    reason: str
    operation: str
    project_id: str
    topics: list[str]
    arena: str
    limit: int
    max_age_days: int
    fingerprint: str
    status: str = "queued"
    attempts: int = 0
    max_attempts: int = 3
    reason_code: str = ""
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
    deadline: datetime | None = None
    next_attempt_at: datetime | None = None

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES

    def to_document(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "conversation_id": self.conversation_id,
            "scope": self.scope,
            "question": self.question,
            "reason": self.reason,
            "operation": self.operation,
            "project_id": self.project_id,
            "topics": list(self.topics),
            "arena": self.arena,
            "limit": self.limit,
            "max_age_days": self.max_age_days,
            "fingerprint": self.fingerprint,
            "status": self.status,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "reason_code": self.reason_code,
            "created_at": self.created_at.isoformat(timespec="seconds"),
            "updated_at": self.updated_at.isoformat(timespec="seconds"),
            "deadline": self.deadline.isoformat(timespec="seconds") if self.deadline else None,
            "next_attempt_at": (
                self.next_attempt_at.isoformat(timespec="seconds") if self.next_attempt_at else None
            ),
        }

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> DelegationJob:
        def _dt(value: Any) -> datetime | None:
            return datetime.fromisoformat(str(value)) if value else None

        return cls(
            task_id=str(document["task_id"]),
            conversation_id=str(document.get("conversation_id") or ""),
            scope=str(document.get("scope") or ""),
            question=str(document.get("question") or ""),
            reason=str(document.get("reason") or ""),
            operation=str(document.get("operation") or "collection.discover"),
            project_id=str(document.get("project_id") or "ai26"),
            topics=[str(item) for item in document.get("topics") or []],
            arena=str(document.get("arena") or ""),
            limit=int(document.get("limit") or 20),
            max_age_days=int(document.get("max_age_days") or 90),
            fingerprint=str(document.get("fingerprint") or ""),
            status=str(document.get("status") or "queued"),
            attempts=int(document.get("attempts") or 0),
            max_attempts=int(document.get("max_attempts") or 3),
            reason_code=str(document.get("reason_code") or ""),
            created_at=_dt(document.get("created_at")) or _now(),
            updated_at=_dt(document.get("updated_at")) or _now(),
            deadline=_dt(document.get("deadline")),
            next_attempt_at=_dt(document.get("next_attempt_at")),
        )


class DelegationOutbox:
    """Submit a gap, get a receipt. The worker drains it; the chat never waits."""

    def __init__(
        self,
        store: OutboxStore,
        *,
        max_open_per_conversation: int = DEFAULT_MAX_OPEN_PER_CONVERSATION,
        max_per_day: int = DEFAULT_MAX_PER_DAY,
    ) -> None:
        self.store = store
        self.max_open_per_conversation = max_open_per_conversation
        self.max_per_day = max_per_day

    # -- submit ---------------------------------------------------------
    def submit(
        self, request: DelegationRequest, *, now: datetime | None = None
    ) -> tuple[DelegationJob, bool]:
        """Return (job, created). A repeat of the same gap returns the existing job and created=False."""
        moment = now or _now()
        deadline = request.deadline or (moment + DEFAULT_DEADLINE)
        if deadline <= moment:
            raise InvalidDelegation("a delegation deadline must be in the future")
        if deadline - moment > MAX_DEADLINE:
            raise InvalidDelegation("a delegation deadline may be at most 7 days ahead")

        fingerprint = request.fingerprint()
        existing = self._find(
            lambda doc: doc.get("fingerprint") == fingerprint and doc.get("status") in OPEN_STATUSES
        )
        if existing is not None:
            return existing, False

        open_jobs = self._rows(
            lambda doc: (
                doc.get("conversation_id") == request.conversation_id
                and doc.get("status") in OPEN_STATUSES
            )
        )
        if len(open_jobs) >= self.max_open_per_conversation:
            raise DelegationBudgetExceeded(
                "this conversation already has the maximum number of open research requests",
                open_jobs=len(open_jobs),
            )

        today = moment.date().isoformat()
        submitted_today = self._rows(
            lambda doc: (
                doc.get("conversation_id") == request.conversation_id
                and str(doc.get("created_at") or "").startswith(today)
            )
        )
        if len(submitted_today) >= self.max_per_day:
            raise DelegationBudgetExceeded(
                "this conversation has reached its daily research-request budget",
                submitted_today=len(submitted_today),
            )

        job = DelegationJob(
            task_id=f"research:{request.project_id}:{moment.strftime('%Y%m%dT%H%M%S')}:{secrets.token_hex(4)}",
            conversation_id=request.conversation_id,
            scope=request.scope,
            question=request.question.strip(),
            reason=request.reason.strip(),
            operation=request.operation,
            project_id=request.project_id,
            topics=[topic.strip() for topic in request.topics],
            arena=request.arena,
            limit=int(request.limit),
            max_age_days=int(request.max_age_days),
            fingerprint=fingerprint,
            created_at=moment,
            updated_at=moment,
            deadline=deadline,
        )
        self.store.put(job.task_id, job.to_document())
        return job, True

    # -- worker transitions ---------------------------------------------
    def mark_running(self, task_id: str, *, now: datetime | None = None) -> DelegationJob:
        return self._transition(
            task_id, "running", now=now, allowed=("queued", "deferred", "running")
        )

    def mark_succeeded(self, task_id: str, *, now: datetime | None = None) -> DelegationJob:
        return self._transition(
            task_id, "succeeded", now=now, allowed=("running", "queued", "deferred")
        )

    def mark_deferred(
        self,
        task_id: str,
        *,
        retry_in: timedelta = timedelta(hours=1),
        reason: str = "no_capacity",
        now: datetime | None = None,
    ) -> DelegationJob:
        moment = now or _now()
        job = self._transition(task_id, "deferred", now=moment, allowed=OPEN_STATUSES)
        job.next_attempt_at = moment + retry_in
        job.reason_code = reason
        self.store.put(job.task_id, job.to_document())
        return job

    def mark_failed(
        self, task_id: str, *, reason: str, now: datetime | None = None
    ) -> DelegationJob:
        """A failure is retried up to `max_attempts`; after that it is terminal and says why."""
        moment = now or _now()
        job = self._load(task_id)
        if job.terminal:
            return job
        job.attempts += 1
        job.updated_at = moment
        job.reason_code = reason
        if job.attempts >= job.max_attempts:
            job.status = "failed"
            job.next_attempt_at = None
        else:
            job.status = "deferred"
            job.next_attempt_at = moment + timedelta(hours=job.attempts)
        self.store.put(job.task_id, job.to_document())
        return job

    def cancel(
        self, task_id: str, *, reason: str = "cancelled", now: datetime | None = None
    ) -> DelegationJob:
        return self._transition(task_id, "cancelled", now=now, allowed=OPEN_STATUSES, reason=reason)

    # -- deadlines ------------------------------------------------------
    def expire_due(self, *, now: datetime | None = None) -> int:
        """Cancel every open job whose deadline passed. Returns how many were cancelled."""
        moment = now or _now()
        expired = 0
        for row in self._rows(lambda doc: doc.get("status") in OPEN_STATUSES):
            job = DelegationJob.from_document(row)
            if job.deadline is not None and job.deadline <= moment:
                job.status = "cancelled"
                job.reason_code = "deadline_passed"
                job.updated_at = moment
                job.next_attempt_at = None
                self.store.put(job.task_id, job.to_document())
                expired += 1
        return expired

    # -- read -----------------------------------------------------------
    def status(self, task_id: str) -> DelegationJob | None:
        document = self.store.get(task_id)
        return DelegationJob.from_document(document) if document else None

    def open_jobs(self, *, conversation_id: str | None = None) -> list[DelegationJob]:
        def predicate(doc: Mapping[str, Any]) -> bool:
            if doc.get("status") not in OPEN_STATUSES:
                return False
            return conversation_id is None or doc.get("conversation_id") == conversation_id

        return [DelegationJob.from_document(row) for row in self._rows(predicate)]

    def due(self, *, now: datetime | None = None) -> list[DelegationJob]:
        """What a worker should pick up: queued, or deferred with a retry time that has arrived."""
        moment = now or _now()
        ready: list[DelegationJob] = []
        for row in self._rows(lambda doc: doc.get("status") in OPEN_STATUSES):
            job = DelegationJob.from_document(row)
            if (
                job.status == "queued"
                or job.next_attempt_at is not None
                and job.next_attempt_at <= moment
            ):
                ready.append(job)
        return ready

    # -- internals ------------------------------------------------------
    def _transition(
        self,
        task_id: str,
        status: str,
        *,
        now: datetime | None,
        allowed: Iterable[str],
        reason: str = "",
    ) -> DelegationJob:
        job = self._load(task_id)
        if job.terminal:
            # A late writer must not resurrect a finished job and make the UI claim work is happening.
            return job
        if job.status not in tuple(allowed):
            raise InvalidDelegation(f"cannot move {job.status!r} to {status!r}")
        job.status = status
        job.updated_at = now or _now()
        if reason:
            job.reason_code = reason
        if status in TERMINAL_STATUSES:
            job.next_attempt_at = None
        self.store.put(job.task_id, job.to_document())
        return job

    def _load(self, task_id: str) -> DelegationJob:
        document = self.store.get(task_id)
        if document is None:
            raise InvalidDelegation(f"unknown delegation task: {task_id}")
        return DelegationJob.from_document(document)

    def _rows(self, predicate: Callable[[Mapping[str, Any]], bool]) -> list[Mapping[str, Any]]:
        return self.store.list(predicate)

    def _find(self, predicate: Callable[[Mapping[str, Any]], bool]) -> DelegationJob | None:
        rows = self._rows(predicate)
        return DelegationJob.from_document(rows[0]) if rows else None


def contract_job(job: DelegationJob) -> dict[str, Any]:
    """The shape `research_assistant.Job` validates — so the UI can render a receipt it can trust."""
    return {
        "task_id": job.task_id,
        "operation": job.operation,
        "status": job.status,
        "next_attempt_at": job.next_attempt_at.isoformat() if job.next_attempt_at else None,
    }


def receipt(job: DelegationJob) -> str:
    """What the UI may say. Every branch states what is true now, not what is hoped for."""
    if job.status == "queued":
        when = job.deadline.strftime("%Y-%m-%d %H:%M UTC") if job.deadline else "no deadline"
        return f"Evidence request queued ({job.task_id}); an agent will attempt it by {when}."
    if job.status == "deferred":
        when = (
            job.next_attempt_at.strftime("%Y-%m-%d %H:%M UTC") if job.next_attempt_at else "later"
        )
        return f"Evidence request deferred — no capacity yet ({job.reason_code or 'no_capacity'}); retry after {when}."
    if job.status == "running":
        return f"Evidence request is being worked on ({job.task_id})."
    if job.status == "succeeded":
        return f"Evidence gathered for: {job.question}"
    if job.status == "cancelled":
        if job.reason_code == "deadline_passed":
            return f"Evidence request expired before an agent could run it ({job.task_id}); the answer stays incomplete."
        return f"Evidence request cancelled ({job.reason_code or 'cancelled'})."
    return f"Evidence request failed after {job.attempts} attempt(s): {job.reason_code or 'unknown error'}."
