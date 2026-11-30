# Private AI26 Cyborg Theorist client (#384)

This optional thin UI is disabled by default. It must never be enabled on the
public demo. It uses the existing private AI26 dashboard, and is intended for
the authenticated localhost Admin deployment (#385). Configure Streamlit OIDC
privately and configure an authenticated Analysis-owned HTTPS service.

Private runtime variables (names only):

- LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED=1
- LACLAUGPT_VIS_RESEARCH_SERVICE_URL
- LACLAUGPT_VIS_RESEARCH_SERVICE_TOKEN

Keep identity provider settings, real endpoint and credentials outside Git;
no browser token, Mongo/Redis access, or model inference in Visualization.
The service token is a narrowly scoped delegation credential; upstream must
authorize the authenticated UI principal against its own ACL. Do not accept
the principal header from untrusted callers. Require TLS, bounded request
deadlines and explicit AI26-only authorization.

## Proposed service contract for Analysis #602

POST /v1/research/query accepts the Query model in research_assistant.py.
POST /v1/research/status accepts only project_id, contract_version,
conversation_id and request_id. Both return Result. See the typed models for
fields/enums. The server owns durable chat history, task/result persistence,
authorization, shared 24-hour cache and cache invalidation, single-flight
deduplication, existing RetrievalBackend, canonical references, and dispatch.
A retry with the same request ID must not create a duplicate task. Status
lookups must check ownership and not launch new work. No raw queries/prompts
on Redis streams. Context includes the server-owned conversation and filters;
a reset is a new conversation, not a deletion of durable history.

A gap must be queued asynchronously through Collection #519, with a durable
task ID/status, without waiting for the result. Deferred status must reflect
the one-hour retry policy. Cached results include original timestamp and
provenance; direct retrieval must be explicitly labeled. Collection-ready
events invalidate affected negative and positive caches after indexing.

This is a proposed boundary, not a claim that Analysis already serves these
routes. The shared transport in Analysis #602/PR #604 is incomplete. Do not
enable the client until the upstream service is implemented and verified.
Required remaining integration: service adapters, persistent conversation
reconnect, report/trend page integration and cross-repository deployment
tests, scientific evaluation and cache/concurrency tests. Existing local
report pages are unchanged.


## Reconnecting to a Cyborg Theorist request

Copy the conversation ID and request ID shown beneath your question. After
reloading or signing in again, open **Reconnect to a research request**, enter
both IDs and choose **Look up request**. Repeat the lookup for an updated
status or answer. The private client submits only the identifiers and contract
scope to the status endpoint. The service must authorize ownership on every
lookup. This retrieves one result, including its evidence and delegated jobs.
Restoring the full conversation requires a service-side history endpoint.

## Daily trend view (read-only, admin profile only)

Analysis publishes the deterministic comparison (`agent_trends`, #602) as JSON. Point the private
admin dashboard at a published file:

```bash
LACLAUGPT_VIS_ADMIN_MODE=1 LACLAUGPT_VIS_TRENDS_JSON=/path/to/trends.json \
LACLAUGPT_VIS_SERVER_HOST=127.0.0.1 LACLAUGPT_VIS_SERVER_PORT=8601 \
LACLAUGPT_VIS_DEMO_PASSWORD='<private>' \
python -m streamlit run src/laclaugpt_visualization/ai26_dashboard.py
```

The section renders only in the admin profile — never in the public demo — and it is deliberately
subordinate to Analysis's verdict:

- the `verdict` chooses the sentence above the table, so a `coverage_confounded` window cannot be
  read as movement (the measured case: a 2.6 %→12.5 % "rise" while daily volume fell by a third);
- the numbers are the published ones, shown as percentages, with no recomputation or ranking;
- both windows and their record counts are printed, so a reader can see the denominators;
- an unknown verdict or label status, an incomplete window or an unreadable file is reported as
  *unavailable* rather than approximated — a newer Analysis must fail loudly here.

## Surviving a reload (conversation persistence)

The conversation id and request ids live in `st.session_state`, which dies with the browser session:
close the tab and every submitted question becomes an orphan the researcher can only recover by
having copied its ids earlier. Set a private file to keep them:

```bash
LACLAUGPT_VIS_RESEARCH_CONVERSATION_FILE=~/.local/state/laclaugpt-ai26/conversation.json
```

- **Opt-in and private.** Nothing is written unless the variable is set; the file is created with
  mode `0600` at creation, and no credential is ever part of the payload.
- **No second history.** A turn stores the question and the last result *reference* it saw. The
  answer of record stays in the service; re-attaching asks for status by `request_id`.
- **A reload re-uses the conversation id**, so follow-up questions continue the same conversation,
  and unresolved requests from the previous session are listed by `request_id` at start-up.
- **Corrupt or foreign state is refused, not replaced.** A payload that fails validation (wrong
  project, malformed id, half a turn) raises `ConversationError`; the UI says the stored
  conversation was not restored instead of quietly starting a fresh one and hiding the loss.
- `request_id` is deliberately preserved: a retry that minted a new id would create a second job
  upstream instead of deduplicating against the original.
