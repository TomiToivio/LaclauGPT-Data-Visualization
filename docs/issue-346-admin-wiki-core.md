# Issue #346 — Private admin dashboard: increment 1

**Status:** increment 1 of N, on `feature/issue-346-admin-wiki-core`
**Owner:** coordinating agent (Ai)
**Scope of this increment:** entity-wiki core (§1 knowledge base — the
acceptance item "editable entity wiki with exact lookup and revision
history"). No UI yet, no new mandatory backend, no embeddings required.

## Architecture decisions (short form)

The issue's own constraints decide the shape:

- **Existing UI first**: this repo is the Streamlit application; the admin
  profile already exists (`admin_profile.py` — loopback-only, authenticated,
  never the demo, fail-closed) and the plugin/permission system
  (`plugins.py`: `Permission.ADMIN`, audit-required mutating plugins) is the
  integration point for later increments.
- **Canonical source of truth = repository-backed JSON**, stored under the
  app's `data_dir` (`src/laclaugpt_visualization/config.py`). Wiki/vector
  indexes would be projections; in this increment there is no index at all —
  exact lookup is a file read, so it works with zero embeddings and zero LLM.
- **One file per entity + one append-only revision log per entity.**
  `wiki/entities/<id>.json` is the canonical record (human-editable,
  git-diffable); `wiki/revisions/<id>.jsonl` is the audit trail (actor,
  timestamp, before/after, reason). Rollback = restoring a revision snapshot
  as the new canonical record, never mutating history.
- **Deny by default / audit** stays with the existing admin profile; the
  domain layer never sees credentials (no password handling here).
- No relationships graph, RAG, or operations pages in this increment — those
  are separate increments wired through the plugin system.

## Files

- Create: `src/laclaugpt_visualization/admin_wiki.py` — models + store
- Create: `tests/test_admin_wiki.py`
- Create: `docs/issue-346-admin-wiki-core.md` — this note

## Open questions for later increments

- Wiki editing UI: plain Markdown field + structured fields side by side
  (issue requirement) — needs the Streamlit page + `admin_profile` wiring.
- Multi-language labels and transliteration dictionaries (§5) — model
  already carries `labels: {lang: value}`.
- LLM-assisted drafting and retrieval-grounded Q&A — must be a separate
  capability-gated path; never rewrite approved knowledge automatically.