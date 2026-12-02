# Durable research delegation (#384)

The assistant may ask for evidence it does not have. It may not wait for it, and it may not imply it has it.
This is the client-side half: `src/laclaugpt_visualization/research_delegation.py` turns a named gap into a
bounded `collection.discover` job plus a receipt the UI can show honestly.

## Receipt, never a guess

| state | what the UI may say |
| --- | --- |
| `queued` | "queued; an agent will attempt it by <deadline>" |
| `deferred` | "no capacity yet; retry after <time>" |
| `running` | "being worked on" |
| `succeeded` | "evidence gathered for: <question>" — then the answer must be **regenerated** |
| `failed` | "failed after N attempt(s): <reason>" |
| `cancelled` | "expired before an agent could run it; the answer stays incomplete" |

The last row matters most: a passed deadline is a `cancelled` job with `reason_code: "deadline_passed"`, not
a job that stays `queued` forever and lets the chat imply progress.

## Rules

- **One open job per gap.** The fingerprint covers project, scope, operation, normalised question, topics,
  arena and bounds. Asking again returns the same job; a different arena or scope is a different gap.
- **Budget.** Three open jobs per conversation, ten submissions per day, both configurable. Exceeding either
  raises `DelegationBudgetExceeded` with the counts, so the UI can say why instead of dropping the request.
- **Bounded before the network.** `collection.discover` only, limit ≤ 50, `max_age_days` ≤ 90, ≤ 10 topics,
  deadline in the future and ≤ 7 days ahead.
- **Monotonic.** `succeeded`, `failed`, `cancelled` are terminal; a late worker cannot resurrect a job and
  make the UI claim work is still happening.
- **Retries are visible.** `mark_failed` increments attempts, schedules a retry (1 h, 2 h), and after three
  attempts leaves a terminal `failed` with its reason.
- **`due()`** is the worker's query: queued jobs, plus deferred jobs whose retry time has arrived.

## Wiring

The outbox is a library over an `OutboxStore` protocol (`put`/`get`/`list`); a Mongo collection satisfies it
with a thin adapter, exactly as with the research cache. `contract_job(job)` returns the dict that
`research_assistant.Job` validates, so the same receipt can be carried in a `Result.jobs` list.

The worker that drains `due()` is the shared dispatcher (Analysis-owned). Until it exists, this queue is
durable and idle — which is the honest state, rather than a UI that says "collecting" with nothing behind it.

## Not implemented here

- The chat page button that submits a gap (the page and its authorization are separate work).
- The dispatcher that consumes `due()`.
- Human-reviewed evaluation of whether the gaps the assistant names are the right ones.
