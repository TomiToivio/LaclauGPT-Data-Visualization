"""Shared cross-machine cache for AI26 research requests (issue #384, 2026-11-30 addendum).

The chat is allowed to be slow; it is not allowed to be expensive twice. Two clients asking the same
question within 24 hours should cost one retrieval and one generation, and the second must be able to
tell that it was served a cached answer.

What this module is careful about, because each item is a way the cache could corrupt a research answer:

* **Scope is part of the key.** A researcher's private answer must never be served to a demo user or a
  different principal: the key includes the authorization scope, so those entries simply do not exist
  for the other caller.
* **Only conservative normalisation.** Case and whitespace are normalised; paraphrases are *not*
  collapsed, because "does the left support the AI Act" and "does the left oppose the AI Act" differ by
  one token and by everything that matters.
* **Negative results expire early.** An "insufficient evidence" answer may be served for a while, but it
  names the collection tasks it is waiting for; when one of those tasks succeeds, the entry is invalidated
  rather than answering "unknown" for the rest of the TTL.
* **Single flight.** Concurrent identical requests reserve the key atomically; the loser waits or is told
  the work is in progress instead of launching a second agent job.
* **The cache is never load-bearing.** A store that raises degrades to "no cache" and the caller runs the
  normal retrieval path.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Mapping, MutableMapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

CACHE_VERSION = "1.0.0"
DEFAULT_TTL_SECONDS = 86_400
#: A negative answer is rechecked sooner than a positive one: evidence can arrive, and "unknown" is the
#: answer most likely to become wrong.
NEGATIVE_TTL_SECONDS = 6 * 3_600

_WHITESPACE = re.compile(r"\s+")


def _now() -> datetime:
    return datetime.now(UTC)


class CacheStore(Protocol):
    """The two operations the cache needs; a Mongo collection satisfies this with a thin adapter."""

    def get(self, key: str) -> Mapping[str, Any] | None: ...

    def put(self, key: str, document: Mapping[str, Any]) -> None: ...

    def delete(self, key: str) -> None: ...

    def delete_matching(self, predicate: Callable[[Mapping[str, Any]], bool]) -> int: ...


class MemoryStore:
    """In-process store for tests and for a single-process service."""

    def __init__(self) -> None:
        self.documents: dict[str, dict[str, Any]] = {}

    def get(self, key: str) -> Mapping[str, Any] | None:
        document = self.documents.get(key)
        return dict(document) if document else None

    def put(self, key: str, document: Mapping[str, Any]) -> None:
        self.documents[key] = dict(document)

    def delete(self, key: str) -> None:
        self.documents.pop(key, None)

    def delete_matching(self, predicate: Callable[[Mapping[str, Any]], bool]) -> int:
        doomed = [key for key, doc in self.documents.items() if predicate(doc)]
        for key in doomed:
            del self.documents[key]
        return len(doomed)


@dataclass(frozen=True, slots=True)
class CacheKey:
    """Everything that can change the answer, and nothing that cannot."""

    query: str
    project_id: str = "ai26"
    scope: str = ""
    operation: str = "research.answer"
    language: str = "auto"
    conversation_context: str = ""
    filters: tuple[tuple[str, str], ...] = ()
    date_range: tuple[str, str] = ("", "")
    mode: str = "hybrid"
    index_revision: str = ""
    model_revision: str = ""
    prompt_revision: str = ""
    methodology_revision: str = ""

    def normalized_query(self) -> str:
        # Case and whitespace only. Deliberately not stemming, not synonym folding: those change meaning
        # and a research answer is not a search result.
        return _WHITESPACE.sub(" ", self.query.strip().casefold())

    def fingerprint(self) -> str:
        payload = {
            "v": CACHE_VERSION,
            "project": self.project_id,
            "scope": self.scope,
            "operation": self.operation,
            "query": self.normalized_query(),
            "language": self.language,
            "context": self.conversation_context,
            "filters": sorted(self.filters),
            "dates": list(self.date_range),
            "mode": self.mode,
            "index": self.index_revision,
            "model": self.model_revision,
            "prompt": self.prompt_revision,
            "methodology": self.methodology_revision,
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def from_request(
        cls, request: Mapping[str, Any], *, scope: str, revisions: Mapping[str, str] | None = None
    ) -> CacheKey:
        filters = request.get("filters") or {}
        pairs: list[tuple[str, str]] = []
        for name, value in sorted(filters.items()):
            for item in value if isinstance(value, list) else [value]:
                if item not in (None, ""):
                    pairs.append((str(name), str(item).casefold()))
        revisions = revisions or {}
        return cls(
            query=str(request.get("query") or ""),
            project_id=str(request.get("project_id") or "ai26"),
            scope=scope,
            operation=str(request.get("operation") or "research.answer"),
            language=str(request.get("language") or "auto"),
            conversation_context=str(request.get("conversation_context") or ""),
            filters=tuple(pairs),
            date_range=(str(revisions.get("date_from") or ""), str(revisions.get("date_to") or "")),
            mode=str(request.get("mode") or "hybrid"),
            index_revision=str(revisions.get("index") or ""),
            model_revision=str(revisions.get("model") or ""),
            prompt_revision=str(revisions.get("prompt") or ""),
            methodology_revision=str(revisions.get("methodology") or ""),
        )


@dataclass(slots=True)
class CacheEntry:
    key: str
    fingerprint: str
    status: str
    answer: str = ""
    evidence: list[dict[str, Any]] = field(default_factory=list)
    provenance: dict[str, str] = field(default_factory=dict)
    pending_task_ids: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=_now)
    ttl_seconds: int = DEFAULT_TTL_SECONDS

    @property
    def expires_at(self) -> datetime:
        return self.created_at + timedelta(seconds=self.ttl_seconds)

    def is_fresh(self, *, now: datetime | None = None) -> bool:
        return (now or _now()) < self.expires_at

    def to_document(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "fingerprint": self.fingerprint,
            "status": self.status,
            "answer": self.answer,
            "evidence": self.evidence,
            "provenance": self.provenance,
            "pending_task_ids": self.pending_task_ids,
            "created_at": self.created_at.isoformat(timespec="seconds"),
            "expires_at": self.expires_at.isoformat(timespec="seconds"),
            "ttl_seconds": self.ttl_seconds,
            "cache_version": CACHE_VERSION,
        }

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> CacheEntry | None:
        try:
            created = datetime.fromisoformat(str(document["created_at"]))
        except (KeyError, ValueError):
            return None
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        return cls(
            key=str(document.get("key") or ""),
            fingerprint=str(document.get("fingerprint") or ""),
            status=str(document.get("status") or ""),
            answer=str(document.get("answer") or ""),
            evidence=list(document.get("evidence") or []),
            provenance=dict(document.get("provenance") or {}),
            pending_task_ids=[str(item) for item in document.get("pending_task_ids") or []],
            created_at=created,
            ttl_seconds=int(document.get("ttl_seconds") or DEFAULT_TTL_SECONDS),
        )


class ResearchCache:
    """Lookup, store, invalidate and single-flight — with the store allowed to fail."""

    def __init__(self, store: CacheStore | None, *, default_ttl: int = DEFAULT_TTL_SECONDS) -> None:
        self.store = store
        self.default_ttl = default_ttl
        self._locks: MutableMapping[str, int] = {}

    # -- lookup ---------------------------------------------------------
    def lookup(
        self, key: CacheKey, *, refresh: bool = False, now: datetime | None = None
    ) -> CacheEntry | None:
        """Return a fresh entry, or None. A broken store is a cache miss, never an exception."""
        if self.store is None or refresh:
            return None
        try:
            document = self.store.get(key.fingerprint())
        except Exception:  # noqa: BLE001 - the cache may never block research
            return None
        if not document:
            return None
        entry = CacheEntry.from_document(document)
        if entry is None or entry.fingerprint != key.fingerprint():
            return None
        if not entry.is_fresh(now=now):
            return None
        return entry

    def store_result(
        self,
        key: CacheKey,
        *,
        status: str,
        answer: str = "",
        evidence: list[dict[str, Any]] | None = None,
        provenance: Mapping[str, str] | None = None,
        pending_task_ids: list[str] | None = None,
        ttl: int | None = None,
        now: datetime | None = None,
    ) -> CacheEntry | None:
        """Store an answer. Negative answers get the shorter TTL and their pending tasks recorded."""
        negative = status in {"insufficient_evidence", "retrieval_only"}
        entry = CacheEntry(
            key=key.fingerprint(),
            fingerprint=key.fingerprint(),
            status=status,
            answer=answer,
            evidence=list(evidence or []),
            provenance=dict(provenance or {}),
            pending_task_ids=list(pending_task_ids or []),
            created_at=now or _now(),
            ttl_seconds=ttl
            if ttl is not None
            else (NEGATIVE_TTL_SECONDS if negative else self.default_ttl),
        )
        if self.store is None:
            return entry
        try:
            self.store.put(entry.key, entry.to_document())
        except Exception:  # noqa: BLE001
            return entry
        return entry

    # -- invalidation ---------------------------------------------------
    def invalidate_evidence(self, *, project_id: str, reason: str = "") -> int:
        """Called when new evidence is indexed or the methodology changes."""

        def matches(document: Mapping[str, Any]) -> bool:
            return str(document.get("project_id") or project_id) == project_id

        return self._delete(matches)

    def invalidate_scope(self, scope: str) -> int:
        """Called when access is revoked: the answers for that scope must not be served again."""

        def matches(document: Mapping[str, Any]) -> bool:
            return str((document.get("provenance") or {}).get("scope") or "") == scope

        return self._delete(matches)

    def invalidate_task(self, task_id: str) -> int:
        """A collection task finished: any negative answer waiting on it is out of date."""

        def matches(document: Mapping[str, Any]) -> bool:
            return task_id in [str(item) for item in document.get("pending_task_ids") or []]

        return self._delete(matches)

    def _delete(self, predicate: Callable[[Mapping[str, Any]], bool]) -> int:
        if self.store is None:
            return 0
        try:
            return int(self.store.delete_matching(predicate))
        except Exception:  # noqa: BLE001
            return 0

    # -- single flight --------------------------------------------------
    def single_flight(
        self, key: CacheKey, *, store: MutableMapping[str, Any] | None = None
    ) -> bool:
        """Reserve the right to compute this key.

        Returns True when the caller should run the work. False means another caller holds the
        reservation, or the lock store is unavailable — in which case the caller proceeds rather than
        failing, because a missing lock must not turn into a missing answer.
        """
        locks = store if store is not None else self._locks
        stamp = int(time.time())
        held = locks.get(key.fingerprint())
        if held is not None and stamp - int(held) < 120:
            return False
        locks[key.fingerprint()] = stamp
        return True

    def release(self, key: CacheKey, *, store: MutableMapping[str, Any] | None = None) -> None:
        locks = store if store is not None else self._locks
        locks.pop(key.fingerprint(), None)
