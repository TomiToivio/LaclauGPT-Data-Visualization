# Shared research cache (#384)

Repeated questions should cost one retrieval and one generation, not two. This is the cache contract the
research service uses, implemented in `src/laclaugpt_visualization/research_cache.py`.

## What is cached

| operation | cached? | TTL |
| --- | --- | --- |
| `rag.retrieve` | yes — deterministic evidence list, no generation | 24 h |
| `research.answer` | yes — evidence + synthesized answer + provenance | 24 h |
| `insufficient_evidence` | yes — but for **6 h**, and it names the collection tasks it waits on | 6 h |

The two operations are cached **separately**: a retrieval-only request must never be served a generated
answer, and a generated answer must never be presented as if it were retrieved evidence.

## The key

Everything that can change the answer is in it, and nothing that cannot:

```
project · authorization scope · operation · normalized query · language ·
conversation context · filters · date range · retrieval mode ·
index revision · model revision · prompt revision · methodology revision
```

- **Normalisation is case and whitespace only.** No stemming, no synonym folding: "does the left support
  the AI Act" and "does the left oppose the AI Act" differ by one token and must not share an answer.
- **Scope is part of the key**, so a researcher's private answer simply does not exist for a demo user or
  another principal. Sharing an answer across scopes is not a cache bug that can be fixed later; it is a
  disclosure.

## Invalidation

| trigger | call | effect |
| --- | --- | --- |
| new records indexed, codebook/methodology change | `invalidate_evidence(project_id=…)` | drops the project's entries |
| access revoked for a scope | `invalidate_scope(scope)` | drops that scope's entries only |
| a collection task succeeds | `invalidate_task(task_id)` | drops the negative answers that were waiting on it |

The third one is the rule from the issue that is easiest to get wrong: **a cached "insufficient evidence"
must not survive the arrival of the evidence.** A negative answer carries the `pending_task_ids` it names,
and a finished task invalidates it, so the user is not told "unknown" for six hours after the gap closed.

## Single flight

`single_flight(key)` reserves the key for 120 seconds and returns False when another caller holds it, so
concurrent identical questions do not launch two agent jobs. Different questions never block each other,
and a stale reservation (a worker that died) is reclaimable.

A missing lock is not a missing answer: if the lock store is unavailable the caller proceeds.

## Failure behaviour

The cache is never load-bearing. A store that raises is a miss (`lookup` returns None, `store_result`
still returns the entry, invalidation returns 0), so a Mongo or Redis outage degrades to the ordinary
retrieval path instead of failing the chat or — worse — the analysis pipeline.

## What the UI must show

`Result.cached` already exists in the client contract. When it is true the UI must show the answer's
original timestamp and the coverage/index/model revisions it was computed under, and offer refresh. A
cached answer presented as fresh is a provenance bug, not a UX nicety.

## Not implemented here

- **The service that stores these entries.** The cache is a library with a `CacheStore` protocol; the
  Mongo adapter and the request handler belong to the RAG service (Analysis owns the retrieval backend,
  Visualization owns the client).
- **The chat page** and its authorization — separate work in this repository.
- **Fire-and-forget collection requests** are already modelled in the client contract (`Job` with
  `collection.discover`); the dispatcher that carries them is the shared transport owned by Analysis.
