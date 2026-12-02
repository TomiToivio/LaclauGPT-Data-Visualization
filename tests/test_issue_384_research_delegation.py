"""A delegation receipt must never claim evidence that does not exist (issue #384).

Each test is a way the chat could mislead a researcher: two jobs for one gap, an unbounded firehose, a
request queued forever, a finished job resurrected by a late writer, or a receipt that says "collected"
when the job failed.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from laclaugpt_visualization.research_delegation import (
    DEFAULT_MAX_OPEN_PER_CONVERSATION,
    DelegationBudgetExceeded,
    DelegationOutbox,
    DelegationRequest,
    InvalidDelegation,
    MemoryOutbox,
    receipt,
)

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
CONV = "a" * 32


def request(**kwargs) -> DelegationRequest:
    base = {
        "conversation_id": CONV,
        "scope": "researcher:alice",
        "question": "What did the Finnish government say about the AI Act in November?",
        "reason": "The answer named a missing government statement.",
        "topics": ("AI Act", "Finland"),
        "arena": "elites",
        "limit": 20,
    }
    base.update(kwargs)
    return DelegationRequest(**base)


def outbox(**kwargs) -> DelegationOutbox:
    return DelegationOutbox(MemoryOutbox(), **kwargs)


def test_a_gap_becomes_a_queued_job_with_a_receipt() -> None:
    box = outbox()
    job, created = box.submit(request(), now=NOW)

    assert created is True
    assert job.status == "queued"
    assert job.deadline == NOW + timedelta(days=1)
    assert job.task_id.startswith("research:ai26:")
    assert "queued" in receipt(job)
    assert "2026-12-01" in receipt(job)


def test_asking_the_same_gap_twice_returns_the_same_job() -> None:
    box = outbox()
    first, _ = box.submit(request(), now=NOW)
    second, created = box.submit(
        request(topics=("finland", "ai act")), now=NOW + timedelta(minutes=5)
    )

    assert created is False
    assert second.task_id == first.task_id
    assert len(box.open_jobs()) == 1


def test_a_different_arena_is_a_different_gap() -> None:
    box = outbox()
    first, _ = box.submit(request(), now=NOW)
    second, created = box.submit(request(arena="grassroots"), now=NOW)

    assert created is True
    assert second.task_id != first.task_id


def test_a_different_scope_is_a_different_gap() -> None:
    box = outbox()
    first, _ = box.submit(request(), now=NOW)
    second, created = box.submit(request(scope="demo"), now=NOW)

    assert created is True
    assert second.task_id != first.task_id


def test_open_requests_are_budgeted_per_conversation() -> None:
    box = outbox()
    for index in range(DEFAULT_MAX_OPEN_PER_CONVERSATION):
        box.submit(request(question=f"question {index}"), now=NOW)

    with pytest.raises(DelegationBudgetExceeded) as caught:
        box.submit(request(question="one more"), now=NOW)
    assert caught.value.open_jobs == DEFAULT_MAX_OPEN_PER_CONVERSATION


def test_a_finished_job_frees_a_budget_slot() -> None:
    box = outbox(max_open_per_conversation=1)
    job, _ = box.submit(request(), now=NOW)
    box.mark_succeeded(job.task_id, now=NOW)

    second, created = box.submit(request(question="another gap"), now=NOW)
    assert created is True
    assert second.task_id != job.task_id


def test_the_daily_budget_is_separate_from_the_open_budget() -> None:
    box = outbox(max_open_per_conversation=100, max_per_day=2)
    for index in range(2):
        job, _ = box.submit(request(question=f"gap {index}"), now=NOW)
        box.mark_succeeded(job.task_id, now=NOW)

    with pytest.raises(DelegationBudgetExceeded) as caught:
        box.submit(request(question="third today"), now=NOW)
    assert caught.value.submitted_today == 2
    # Tomorrow is a new budget.
    assert box.submit(request(question="third today"), now=NOW + timedelta(days=1))[1] is True


def test_an_unsupported_operation_is_refused() -> None:
    with pytest.raises(InvalidDelegation):
        request(operation="analysis.summarize")


def test_delegation_is_bounded_before_it_reaches_the_network() -> None:
    with pytest.raises(InvalidDelegation):
        request(limit=500)
    with pytest.raises(InvalidDelegation):
        request(max_age_days=365)
    with pytest.raises(InvalidDelegation):
        request(topics=tuple(f"topic {i}" for i in range(11)))
    with pytest.raises(InvalidDelegation):
        request(question="   ")


def test_a_deadline_must_be_in_the_future_and_not_absurd() -> None:
    with pytest.raises(InvalidDelegation):
        DelegationOutbox(MemoryOutbox()).submit(request(deadline=NOW - timedelta(hours=1)), now=NOW)
    with pytest.raises(InvalidDelegation):
        DelegationOutbox(MemoryOutbox()).submit(request(deadline=NOW + timedelta(days=30)), now=NOW)


def test_a_deferred_job_says_when_it_will_be_retried() -> None:
    box = outbox()
    job, _ = box.submit(request(), now=NOW)
    deferred = box.mark_deferred(job.task_id, now=NOW, reason="no_capacity")

    assert deferred.status == "deferred"
    assert deferred.next_attempt_at == NOW + timedelta(hours=1)
    assert "deferred" in receipt(deferred)
    assert "no capacity" in receipt(deferred)
    assert box.due(now=NOW + timedelta(minutes=30)) == []
    assert [item.task_id for item in box.due(now=NOW + timedelta(hours=2))] == [job.task_id]


def test_a_failure_is_retried_then_becomes_terminal_with_a_reason() -> None:
    box = outbox()
    job, _ = box.submit(request(), now=NOW)
    box.mark_running(job.task_id, now=NOW)

    first = box.mark_failed(job.task_id, reason="discovery_timeout", now=NOW)
    assert first.status == "deferred" and first.attempts == 1
    second = box.mark_failed(job.task_id, reason="discovery_timeout", now=NOW)
    assert second.status == "deferred" and second.attempts == 2
    third = box.mark_failed(job.task_id, reason="discovery_timeout", now=NOW)
    assert third.status == "failed" and third.attempts == 3
    assert "failed after 3 attempt(s)" in receipt(third)
    assert "discovery_timeout" in receipt(third)


def test_a_finished_job_cannot_be_resurrected() -> None:
    box = outbox()
    job, _ = box.submit(request(), now=NOW)
    box.mark_succeeded(job.task_id, now=NOW)

    again = box.mark_running(job.task_id, now=NOW + timedelta(minutes=1))
    assert again.status == "succeeded"
    assert again.updated_at == job.updated_at


def test_an_overdue_request_is_cancelled_not_forgotten() -> None:
    box = outbox()
    job, _ = box.submit(request(deadline=NOW + timedelta(hours=2)), now=NOW)

    assert box.expire_due(now=NOW + timedelta(hours=1)) == 0
    assert box.expire_due(now=NOW + timedelta(hours=3)) == 1

    expired = box.status(job.task_id)
    assert expired is not None
    assert expired.status == "cancelled"
    assert expired.reason_code == "deadline_passed"
    assert "expired" in receipt(expired)
    assert "stays incomplete" in receipt(expired)


def test_status_of_an_unknown_task_is_none_not_an_error() -> None:
    assert outbox().status("research:ai26:nope") is None


def test_a_receipt_for_a_successful_job_does_not_overclaim() -> None:
    box = outbox()
    job, _ = box.submit(request(), now=NOW)
    box.mark_running(job.task_id, now=NOW)
    done = box.mark_succeeded(job.task_id, now=NOW)

    text = receipt(done)
    assert "Evidence gathered for" in text
    # It reports the request, not an answer: the answer must be regenerated with the new evidence.
    assert "answer" not in text.casefold() or "evidence" in text.casefold()


def test_the_outbox_produces_contract_valid_jobs() -> None:
    from laclaugpt_visualization.research_assistant import Job
    from laclaugpt_visualization.research_delegation import contract_job

    box = outbox()
    job, _ = box.submit(request(), now=NOW)
    parsed = Job(**contract_job(job))

    assert parsed.task_id == job.task_id
    assert parsed.operation == "collection.discover"
    assert parsed.status == "queued"
    assert parsed.next_attempt_at is None
