"""The shared research cache must be safe before it is fast (issue #384, 2026-11-30 addition).

These tests are about the ways a cache can corrupt a research answer: serving one principal's answer to
another, collapsing two questions that differ in meaning, answering "unknown" for a day after the
evidence arrived, and launching two agent jobs for one question.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from laclaugpt_visualization.research_cache import (
    CACHE_VERSION,
    DEFAULT_TTL_SECONDS,
    NEGATIVE_TTL_SECONDS,
    CacheKey,
    MemoryStore,
    ResearchCache,
)

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def key(query: str = "Mitä Vasemmistoliitto sanoo tekoälystä?", **kwargs) -> CacheKey:
    return CacheKey(query=query, **kwargs)


class BrokenStore:
    def get(self, key):
        raise RuntimeError("mongo down")

    def put(self, key, document):
        raise RuntimeError("mongo down")

    def delete(self, key):
        raise RuntimeError("mongo down")

    def delete_matching(self, predicate):
        raise RuntimeError("mongo down")


def test_equal_questions_produce_one_key() -> None:
    assert key("  AI   Act ").fingerprint() == key("ai act").fingerprint()


def test_paraphrases_are_not_collapsed() -> None:
    left = key("Does the left support the AI Act?").fingerprint()
    right = key("Does the left oppose the AI Act?").fingerprint()
    assert left != right


def test_scope_is_part_of_the_key() -> None:
    researcher = key(scope="researcher:alice").fingerprint()
    demo = key(scope="demo").fingerprint()
    assert researcher != demo


def test_filters_dates_and_revisions_change_the_key() -> None:
    base = key(scope="researcher:alice").fingerprint()
    assert key(scope="researcher:alice", filters=(("arena", "elites"),)).fingerprint() != base
    assert (
        key(scope="researcher:alice", date_range=("2026-11-01", "2026-11-30")).fingerprint() != base
    )
    assert key(scope="researcher:alice", index_revision="idx-2").fingerprint() != base
    assert key(scope="researcher:alice", methodology_revision="paper-r7").fingerprint() != base


def test_a_stored_answer_is_served_with_its_provenance_and_cached_flag() -> None:
    cache = ResearchCache(MemoryStore())
    entry = cache.store_result(
        key(scope="researcher:alice"),
        status="answered",
        answer="Vasemmistoliitto frames AI through labour and ownership.",
        evidence=[{"record_id": "statement:1", "source_url": "https://example.invalid/a"}],
        provenance={"model": "gemma4:12b", "index": "idx-1", "scope": "researcher:alice"},
        now=NOW,
    )
    served = cache.lookup(key(scope="researcher:alice"), now=NOW + timedelta(hours=1))

    assert served is not None
    assert served.status == "answered"
    assert served.answer == entry.answer
    assert served.provenance["index"] == "idx-1"
    assert served.created_at == NOW


def test_an_answer_expires_after_the_default_ttl() -> None:
    cache = ResearchCache(MemoryStore())
    cache.store_result(key(), status="answered", answer="x", now=NOW)

    assert cache.lookup(key(), now=NOW + timedelta(seconds=DEFAULT_TTL_SECONDS - 1)) is not None
    assert cache.lookup(key(), now=NOW + timedelta(seconds=DEFAULT_TTL_SECONDS + 1)) is None


def test_a_negative_answer_expires_sooner_than_a_positive_one() -> None:
    cache = ResearchCache(MemoryStore())
    cache.store_result(
        key("q-negative"),
        status="insufficient_evidence",
        answer="",
        now=NOW,
        pending_task_ids=["task:1"],
    )
    cache.store_result(key("q-positive"), status="answered", answer="yes", now=NOW)

    later = NOW + timedelta(seconds=NEGATIVE_TTL_SECONDS + 60)
    assert cache.lookup(key("q-negative"), now=later) is None
    assert cache.lookup(key("q-positive"), now=later) is not None
    # Same instant, and the positive entry is still fresh at the same age.
    assert NEGATIVE_TTL_SECONDS < DEFAULT_TTL_SECONDS


def test_refresh_bypasses_the_cache() -> None:
    cache = ResearchCache(MemoryStore())
    cache.store_result(key(), status="answered", answer="cached", now=NOW)

    assert cache.lookup(key(), refresh=True, now=NOW) is None


def test_a_finished_collection_task_invalidates_the_negative_answer() -> None:
    store = MemoryStore()
    cache = ResearchCache(store)
    cache.store_result(
        key("who is this actor"),
        status="insufficient_evidence",
        answer="",
        pending_task_ids=["task:42"],
        now=NOW,
    )

    assert cache.lookup(key("who is this actor"), now=NOW) is not None
    assert cache.invalidate_task("task:42") == 1
    # The question is now answerable again: the next lookup must run the research, not serve "unknown".
    assert cache.lookup(key("who is this actor"), now=NOW) is None


def test_revoking_a_scope_removes_only_that_scope() -> None:
    store = MemoryStore()
    cache = ResearchCache(store)
    cache.store_result(
        key(scope="researcher:alice"),
        status="answered",
        answer="private",
        provenance={"scope": "researcher:alice"},
        now=NOW,
    )
    cache.store_result(
        key(scope="demo"), status="answered", answer="public", provenance={"scope": "demo"}, now=NOW
    )

    assert cache.invalidate_scope("researcher:alice") == 1
    assert cache.lookup(key(scope="researcher:alice"), now=NOW) is None
    assert cache.lookup(key(scope="demo"), now=NOW) is not None


def test_new_evidence_invalidates_the_project() -> None:
    cache = ResearchCache(MemoryStore())
    cache.store_result(key(), status="answered", answer="x", provenance={"scope": "demo"}, now=NOW)

    assert cache.invalidate_evidence(project_id="ai26", reason="new records indexed") == 1
    assert cache.lookup(key(), now=NOW) is None


def test_a_broken_store_is_a_miss_not_an_error() -> None:
    cache = ResearchCache(BrokenStore())

    assert cache.lookup(key(), now=NOW) is None
    assert cache.store_result(key(), status="answered", answer="x", now=NOW) is not None
    assert cache.invalidate_evidence(project_id="ai26") == 0


def test_no_store_at_all_still_serves_the_caller() -> None:
    cache = ResearchCache(None)

    assert cache.lookup(key(), now=NOW) is None
    stored = cache.store_result(key(), status="answered", answer="x", now=NOW)
    assert stored is not None and stored.answer == "x"


def test_single_flight_lets_one_caller_run_the_work() -> None:
    cache = ResearchCache(MemoryStore())
    locks: dict[str, int] = {}

    assert cache.single_flight(key(), store=locks) is True
    assert cache.single_flight(key(), store=locks) is False
    cache.release(key(), store=locks)
    assert cache.single_flight(key(), store=locks) is True


def test_a_different_question_is_not_blocked_by_another_flight() -> None:
    cache = ResearchCache(MemoryStore())
    locks: dict[str, int] = {}

    assert cache.single_flight(key("question one"), store=locks) is True
    assert cache.single_flight(key("question two"), store=locks) is True


def test_a_stale_flight_lock_is_reclaimable() -> None:
    cache = ResearchCache(MemoryStore())
    locks = {key().fingerprint(): 0}  # an ancient reservation, as if a worker died

    assert cache.single_flight(key(), store=locks) is True


def test_entries_are_versioned_so_a_shape_change_is_visible() -> None:
    entry = ResearchCache(MemoryStore()).store_result(key(), status="answered", answer="x", now=NOW)
    document = entry.to_document()

    assert document["cache_version"] == CACHE_VERSION
    assert document["expires_at"] > document["created_at"]


def test_a_request_mapping_builds_a_stable_key() -> None:
    request = {
        "query": "Mitä Vasemmistoliitto sanoo tekoälystä?",
        "operation": "research.answer",
        "language": "fi",
        "filters": {"arena": ["elites", "grassroots"], "platform": "x"},
    }
    one = CacheKey.from_request(request, scope="researcher:alice", revisions={"index": "idx-1"})
    two = CacheKey.from_request(request, scope="researcher:alice", revisions={"index": "idx-1"})
    reordered = CacheKey.from_request(
        {**request, "filters": {"platform": "x", "arena": ["grassroots", "elites"]}},
        scope="researcher:alice",
        revisions={"index": "idx-1"},
    )

    assert one.fingerprint() == two.fingerprint() == reordered.fingerprint()
    # And a different scope is a different answer.
    assert CacheKey.from_request(request, scope="demo").fingerprint() != one.fingerprint()
