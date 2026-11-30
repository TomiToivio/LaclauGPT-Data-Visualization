# AI26 dashboard handover: a copy Jeeves can run (issue #342)

> **Public deployment HOLD (#366):** use an approved, checksummed **AI26-only snapshot** as the first public data source, not a standing live connection from a public host to the primary MongoDB. Full dataset handover is not blanket approval to publish personal/source data. Require a documented legal/source-terms review and the owner's explicit disclosure decision, independent recipient-side privacy audit, EP24 isolation evidence and pinned/hash-verified application dependencies before promotion. A direct live credential requires separate security review and explicit risk acceptance. This runbook documents existing code, not authorization to deploy.

This is the Laskin side of the handover. It records what the development service actually runs,
what a copy needs, and how to produce the one artefact a public copy is allowed to read. The
private dashboard stays the authoritative research surface; the public one is a copy that reads a
versioned bundle and nothing else.

## Snapshot recipient verification (mandatory before public promotion)

Use the versioned **bundle-only** copy; the public host must have no primary-store MongoDB credentials. After authenticated transfer, inspect the manifest and run the complete receiving-side audit on the **exact received bytes**:

```bash
python3 scripts/audit_ai26_demo_snapshot.py --bundle <staged-snapshot-directory>
```

The updater now runs this same full JSONL/graph scan automatically before creating a release, in addition to checking SHA-256 files. It rejects nested review/evidence/provenance keys, any record not explicitly tagged `ai26`, graph elements that explicitly identify a different project, bad file counts or checksums. A hash can prove consistency with a manifest, **not** that the manifest is independently trustworthy. Jeeves still independently inspects the exact received snapshot and verifies data publication policy, project isolation, freshness, HTTPS security and resource limits. **Never promote a production snapshot on test-only evidence.**

## 1. Verified development deployment (Laskin, 2026-11-27)

| Item | Verified value |
| --- | --- |
| Host / endpoint | The Laskin development host (`laskin01`), on its Tailnet address and port 8504 — private network only, never public |
| Repository | `TomiToivio/LaclauGPT-Data-Visualization`, private checkout on the host (path withheld) |
| Branch / served commit | `main` @ `61f0559` (verified in the served checkout; the page footer also prints the revision it first rendered) |
| Entrypoint | `src/laclaugpt_visualization/ai26_dashboard.py` (`streamlit run`) |
| Start command | `.venv/bin/python -m streamlit run src/laclaugpt_visualization/ai26_dashboard.py --server.address <host> --server.port 8504 --server.headless true` |
| Service manager | user unit `ai26-dashboard.service`, `Restart=on-failure`, `RestartSec=20` |
| Environment file | A private unit environment file outside the repository, mode-protected (path withheld) |
| Python / UI stack | Python 3.11.14, Streamlit 1.67.0, plotly, pandas; dependencies declared in `pyproject.toml` (no lockfile — pin a commit instead) |
| Data source | MongoDB (private endpoint, set by `LACLAUGPT_VIS_MONGODB_URI` / `LACLAUGPT_VIS_MONGODB_DATABASE`), collections `ai26__records`, `ai26__analysis_results`, and `kg_meta`/`kg_nodes`/`kg_edges` for the DNA/SNA layers |
| Refresh | manual: sidebar **Refresh now**; no background polling |
| Authentication | none configured on Laskin; the boundary is the Tailnet bind, so a public copy needs its own access control |
| Health | `GET /_stcore/health` → `200` |

Configuration **names** the service uses (values never leave the host):
`LACLAUGPT_VIS_PROFILE`, `_MACHINE`, `_EXECUTION`, `_STORAGE`, `_PROJECT_ID`,
`_BROWSER_DATA_CONTRACT`, `_CALLER`, `_STORAGE_BACKEND`, `_DATA_BACKEND`, `_CACHE_BACKEND`,
`_MESSAGING_BACKEND`, `_OBJECT_BACKEND`, `_SERVER_HOST`, `_SERVER_PORT`, `_DATA_DIR`, `_OUTPUT_DIR`,
`_REDIS_KEY_PREFIX`, `_S3_PREFIX_ROOT`, `_MONGODB_URI`, `_MONGODB_DATABASE`, plus
`LACLAUGPT_REDIS_URL` and the `LACLAUGPT_VIS_S3_*` family.

## 2. Data scope and boundaries

**Jeeves serves the full real-time AI26 dataset** (decision: Tomi, 2026-11-27), read through a
dedicated **read-only** database account. The demo renders only what it can read: it never writes,
never changes review state, and never mutates the store.

**EP24 is permanently out of bounds.** EP24 is an official University of Helsinki project; its
data, services, repositories, exports and review state are governed by university rules and are
not part of this handover. A public copy must not read, copy, mirror, join or publish EP24
material, and must not reuse an EP24 credential, endpoint or export path.

**AI26 is not (yet) an official university project.** It is Tomi's own, so the university rules
that bind EP24 do not apply to it. What still applies is the study's own discipline: no secrets or
endpoints in the repository or in issue text, no media binaries (text-only directive, #450),
respect for each source's terms and the declared sampling frame, and outputs presented as
descriptive observations of a non-official study with the experimental layers labelled.

## 3. What a public copy must not have

The research dashboard reads a private database and offers views that query live services. A copy
therefore:

- renders only **Explore, Networks and Records** (`DEMO_TABS` in `ai26_dashboard.py`);
- does not build the Reports, RAG Chat, Configuration, Hermes or Diagnostics tabs, because those
  read a service, write review state, or expose host configuration;
- names its data source in a banner, with the freshness or as-of stamp, so stale data cannot pass
  for a healthy update;
- never falls back: a live copy with no connection shows the error, and a bundle copy with no
  bundle shows the error, instead of quietly reaching somewhere else.

## 4. Deployment hold (#366)

This section supersedes the earlier public live-feed instructions. **Do not deploy,
transfer real data or promote a public release until the #366 acceptance gates
are satisfied and Tomi explicitly approves public disclosure.** The development
service is not part of this rollout; do not update or restart it as part of #366.
Its historical private live profile needs separate compatibility verification before
the new public snapshot-only runtime is installed there.

The first public copy must use `LACLAUGPT_VIS_DEMO_SOURCE=bundle`, without
MongoDB, Redis or research network access. The full private AI26 dataset and public
display scope are distinct. Shared graph collection provenance has not been proved;
real graph exports and public live mode are disabled. An eventual live feed requires
a physically isolated AI26-only replica or one-way fan-out, reviewed collection-level
find grants, synthetic positive/negative permission checks, credential rotation and
explicit owner approval. Never inspect EP24 to prove isolation.

Use [the snapshot handover runbook](ai26-demo-handover.md) for synthetic packaging,
hash-locked installation, independently authenticated manifest digest, received
artifact verification, staged updates and rollback. Do not use a source checkout
or an editable install on a public host.

## 5. Outstanding acceptance evidence

- Laskin admin: prove exporter collection isolation and the exact approved database;
  document effective permissions without private data or credentials.
- Jeeves: authenticated transfer, audit every received row, verify counts and digest,
  test staging/rollback, reverse proxy rate/connection limits and concurrent sessions.
- Release agents: independently authenticate the application artifact and exact source
  commit; complete reproducible release and promotion acceptance.
- Tomi: explicitly decide lawful basis, source terms, personal data minimization,
  retention, rights, source text redistribution and public-display field scope.
  A separate decision is needed for any standing public-host credential.

Keep #342 and #366 open until the actual acceptance evidence is recorded.
