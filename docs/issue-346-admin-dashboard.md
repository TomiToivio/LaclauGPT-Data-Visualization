# Issue #346 — Private admin dashboard: setup, security model and backlog

**Increments 1–6 on `feature/issue-346-admin-wiki-core`** (PR #468).

The private admin dashboard is a set of admin-only pages in the existing
Streamlit application. It is a *deployment profile*, not a separate app:
`LACLAUGPT_VIS_ADMIN_MODE=true` selects it, the admin profile
(`admin_profile.py`) enforces its preconditions, and without that flag the
pages are absent from the tab list entirely.

## Pages

| Tab (admin mode only) | Domain module | What it does |
| --- | --- | --- |
| Admin Wiki | `admin_wiki.py` / `admin_wiki_page.py` | Entity wiki: create/edit, exact lookup (no LLM), aliases, labels, revision history, rollback |
| Admin Codebooks | `admin_codebooks.py` / `admin_codebooks_page.py` | Codebook layer inspector, effective view with origins and conflicts, reviewable proposal ledger |
| Admin Datasets | `admin_datasets.py` / `admin_datasets_page.py` | Schema, stage completeness, duplicates, bounded paginated preview, allowlisted exports |
| Admin Resolution | `admin_resolution.py` / `admin_resolution_page.py` | Synonym/translation dictionary, candidate lookup, audit trail |

## Security model

- **Fail closed.** Every admin page calls `require_admin(settings)`, which
  checks `is_admin_mode()` and `validate_admin_profile(...)` — loopback host,
  authentication configured, never the public demo. Invalid profile =
  error, not a degraded page.
- **Deny by default for exports.** Dataset exports resolve columns against
  `EXPORTABLE_COLUMNS`; anything else is refused, and previews are bounded.
- **No invented precedence.** Codebook layers are ordered by the operator;
  the effective view reports origins and conflicts instead of asserting
  precedence (the Analysis resolver remains the authority).
- **No silent mutation.** Wiki edits are audited revisions; codebook edits
  enter the reviewable proposal ledger (draft → reviewed → approved →
  applied, human actor at each step); resolution changes write an audit
  trail. Rollback never rewrites history.
- **No secrets in the domain layer.** Pages receive booleans ("password
  configured?"), never credentials. No LLM, embeddings or vector store is
  imported by any domain module.

## Data layout (under `data_dir`)

- `admin/wiki/entities/<id>.json` — canonical entity record
- `admin/wiki/revisions/<id>.jsonl` — entity audit trail
- `admin/codebooks/*.yaml` — approved codebook layers (read)
- `admin/codebooks/proposals/proposals.jsonl` — proposal ledger
- `admin/resolution/resolutions.jsonl` + `resolution_audit.jsonl`

All are plain text, git-diffable.

## Backup / rollback

- Full directory copy of `data_dir/admin/` is the backup; file structure is
  versionable.
- Entity rollback: `EntityWiki.rollback(entity_id, revision, actor, reason)`
  restores a past snapshot as the new canonical record; history is preserved.
- Codebook rollback: a proposal is never auto-applied; reject or re-apply via
  the ledger.

## Tests

- 97 tests across the five domain modules + the MVP acceptance flow
  (`tests/test_issue346_mvp_flow.py`), all passing.
- The MVP flow test demonstrates the issue's acceptance sequence on
  synthetic data: edit wiki entity → add alias/translation → inspect
  effective codebook → find data record → rollback — verified without any
  LLM/embedding import.

## Remaining backlog (not in this PR)

Per the issue's own sequencing, these come next and were deliberately not
stacked on the MVP:

- §4 graph workspace (existing graph explorer + FalkorDB adapter review)
- §6 operations overview (worker health/queues; depends on #329 infra)
- Scoped semantic RAG search with citations and index refresh
- Cross-project isolation tests at the API layer
- Deployment wiring of the admin unit (service file, auth config)