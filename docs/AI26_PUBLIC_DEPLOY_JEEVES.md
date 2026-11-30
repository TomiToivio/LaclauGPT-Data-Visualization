# AI26 public deployment — preparation dossier for Jeeves (#376)

**This document prepares the task; it does not perform it.** Installation, receiving-side verification,
configuration, promotion, operation and closure of #376 belong to Jeeves alone. Nothing here was run against
a Jeeves host, no production data was transferred, and no public endpoint was touched.

What this file adds to the existing runbooks (`docs/ai26-demo-handover.md`,
`docs/AI26_DASHBOARD_HANDOVER.md`) is the part an operator cannot reconstruct from them: **which gates are
actually evidenced today, which are not, the exact artefacts built from the current `main`, and the traps
that were found by running the pipeline rather than reading it.**

## 1. Artefacts built for this handover

**Refreshed 2026-11-30 18:28 EET** against the current `main`. The earlier package (built from `1b23c6e9`)
is recorded below it as superseded, because an operator holding the older tarball must be able to tell that
it is older rather than different.

Built from `main` at `f400eb1a2ee5c737449ab7fb589ada8ab796b054`, on Laskin, with the repository's own
builder:

| field | value |
| --- | --- |
| release | `ai26-demo-app-20261130T182815Z-f400eb1a.tar.gz` |
| archive sha256 | `e925b595e9b28a9cb4ac31f45ca709f6c285e260294012801de8ac7976340434` |
| size | 668,579 bytes |
| members | 119 files |
| source commit | `f400eb1a` (recorded in the manifest, not inferred) |
| built with / requires | Python `3.11.14` / `>=3.11`, platform `linux-x86_64` |
| dashboard schema | `ai26-dashboard-v1` |
| declared absent | credentials, private data, `.env` files, tests, virtualenvs |

Verified twice, by two different mechanisms:

```
$ sha256sum -c ai26-demo-app-20261130T182815Z-f400eb1a.tar.gz.sha256
ai26-demo-app-20261130T182815Z-f400eb1a.tar.gz: OK

$ python scripts/build_ai26_demo_app_release.py --check <archive>
{ "ok": true, "archive": "ai26-demo-app-20261130T182815Z-f400eb1a.tar.gz" }
```

**Superseded package** (still valid, still verifiable, but not current):

```
ai26-demo-app-20261130T165814Z-1b23c6e9.tar.gz
sha256 7c4eca3a5060333db0d8da4c27b58aa8d450fcf2425add703577ef398fc6fcb6
668,237 bytes · 119 files · source commit 1b23c6e9
```

**What changed between the two builds.** Only one functional change touched the deployable surface: the
installer gained `--python` / `PYTHON_BIN`, because on a host whose `python3` is older than the release
runtime the verification step died on an import before it could say anything about the bundle (§3). The other
commits after `f400eb1a` are documentation only (`8d8898d` refreshes this dossier and the phase-retirement
text); they do not change the deployable surface. Re-pin if a later commit changes code.

**The digest above is not an authenticated channel.** Jeeves must receive the release digest through a
channel independent of the artefact (a signed message, a call, a commit — anything that does not travel
with the tarball), or `--manifest-sha256` proves nothing but self-consistency.

## 2. Gate state — evidenced vs. not

The repository holds safeguards; it does not hold an operational acceptance. Reading the code is not
evidence that a deployment gate is met.

| gate | state | where it lives / what is missing |
| --- | --- | --- |
| AI26-only export scope, refused at the boundary | **evidenced in code** | `scripts/export_ai26_demo_bundle.py`: `validate_export_scope`, `_mongo_target_from_env` (fail-closed), `audit_public_record`, `audit_public_payload`; the exporter refuses non-AI26 rather than filtering it |
| Real graph export held | **evidenced in code** | exporter exits with *"real graph export is held until isolated AI26 graph provenance is verified"* unless the hold is lifted — do not lift it on the public host |
| Received-bundle verification before promotion | **evidenced** | `scripts/verify_ai26_demo_snapshot.py --manifest-sha256`, `scripts/audit_ai26_demo_snapshot.py`, and the updater's stage → verify → health-check → atomic switch |
| Promotion, rollback, interrupted transfer | **evidenced by tests** | `tests/test_issue342_promotion_and_isolation.py` (real dirs, stub service manager, flipping health endpoint) |
| Public-display policy (GDPR, source terms, lawful basis, minimisation, retention, permitted fields) | **NOT evidenced** | requires **Tomi's explicit sign-off**; nothing in the repository can supply it |
| Archived media cannot reach the public snapshot | **evidenced by test** | `tests/test_issue_539_public_snapshot_exclusion.py` — the AI26 attachment archive (9 objects verified in Allas, #383) is metadata-only for the snapshot; the bundle audit rejects media references. 19 privacy/snapshot/surface tests pass on `f400eb1a` |
| Admin surfaces cannot appear in a public copy | **evidenced in code** | admin profile is opt-in and loopback-only (`admin_profile.py`), the trends view returns before rendering in demo mode, conversation persistence writes only when `LACLAUGPT_VIS_RESEARCH_CONVERSATION_FILE` is set, and the app release omits `pages/` |
| Production snapshot of the full AI26 corpus | **NOT built here** | built by the Laskin operator and transferred to Jeeves; this dossier deliberately contains none |
| Load behaviour (≈96 s earlier live) | **NOT re-measured** | Jeeves' prewarm/limit/latency work; do not assume the earlier figure is acceptable |

## 3. The verification chain, and one trap that will bite

Run in this order on the **received** artefact, with the release's interpreter:

```bash
python scripts/verify_ai26_demo_snapshot.py --manifest-sha256 "$TRUSTED_DIGEST" bundle/
python scripts/audit_ai26_demo_snapshot.py --bundle bundle/
bash scripts/update_ai26_demo_release.sh --bundle bundle/ --root /srv/ai26-demo \
     --manifest-sha256 "$TRUSTED_DIGEST" --python /opt/ai26-demo/venv/bin/python --dry-run
```

Expected shape (from a synthetic bundle, so the numbers are small on purpose; the revision is whatever
commit produced the bundle):

```
verified 1 file(s), 3 record(s), data_as_of=synthetic, code_revision=<pinned-commit>…
received snapshot audit passed: 3 AI26-only records
dry run: would write /srv/ai26-demo/releases/…, point current at it, restart ai26-demo.service, check http://127.0.0.1:8600/_stcore/health
```

**The trap (found by running it, not by reading it):** the updater used to call a bare `python3`. On a host
whose `python3` is older than the release runtime it died inside verification — `ImportError: cannot import
name 'UTC' from 'datetime'` under Python 3.10 — *before* saying anything about the bundle. That is
indistinguishable from a corrupt artefact, which is the worst possible false negative at promotion time.
`--python` (or `PYTHON_BIN`) now names the interpreter explicitly, and a test forbids reintroducing a bare
`python3` call.

## 4. What Jeeves must obtain from the Laskin operator (not from this repo)

1. The **release archive** above and its digest through an independent channel.
2. A **full AI26 snapshot bundle** (`records.jsonl`, optional `graph.json`, `manifest.json`) built with
   `--from-mongo --approve-scope`, plus its manifest digest through the same independent channel.
3. Confirmation of the **served revision** and of the merged safeguards applicable at that moment
   (the code moves; re-check rather than trusting this table's date).
4. The secure transfer method; the bundle is data, not code, and carries no credentials either.

## 4b. What to re-verify on the day, because it decays

This dossier is a snapshot. Before promoting, re-run these three commands and compare with the table above;
if any differ, take the newer value and say so in the acceptance report rather than reconciling them by
memory.

```bash
git fetch origin && git rev-parse HEAD            # must equal the commit in the release manifest
python scripts/build_ai26_demo_app_release.py --check <archive>
pytest -q tests/test_issue_539_public_snapshot_exclusion.py tests/test_ai26_public_demo_controls.py
```

The last line is the one that matters most now: the AI26 attachment archive is live (9 objects in Allas at
the time of writing), and the only thing preventing archived media from appearing in a public snapshot is
the audit that test pins.

---

## 5. Stop conditions — do not promote if any holds

- The digest arrived in the same channel as the artefact, or no digest was received.
- `verify_ai26_demo_snapshot.py` or `audit_ai26_demo_snapshot.py` fails, or reports any non-AI26 scope.
- Counts, platform/arena coverage or `data_as_of` disagree with the authorised AI26 source statistics.
- The received bundle carries graph payloads while the graph hold is in force.
- The public host has any credential for the research Mongo, Redis, S3/Allas, or the private network.
- The demo mode/profile flag is not set, or the bind is not loopback behind the HTTPS proxy.
- Tomi's public-display sign-off is not recorded on #376.
- The health check fails after the switch — roll back to `previous` and report, do not "fix" in place.

## 6. Do-not list (from #376, restated where it is easy to violate)

- No EP24 — not access, not inspect, not copy, not join, not mirror, not expose; not even graph data of
  unproven provenance. It is a University of Helsinki project and permanently excluded.
- No primary MongoDB/Redis/S3 credentials and no private research-network access on the public host.
- No research workbench, uploads, review-state writes, internal diagnostics, private identifiers or raw
  graph downloads in the public copy.
- No public-to-private writeback, and no blind deployment of `main`: pin the exact commit.
- Do not mark the deployment complete from evidence that only shows merged code.

## 7. Rollback

`update_ai26_demo_release.sh` keeps `releases/<stamp>` and switches `current` only after every checksum
matches and the health endpoint answers; a failed update restores the previous release. Manual rollback is
re-pointing `current` at the last known-good stamp and restarting the service — retain at least that one
stamp, and test the rollback once before it is needed.

## 8. What only Tomi can decide

- The public disclosure policy and the permitted public fields.
- Whether the corpus snapshot may leave Laskin at all, and to which host.
- Whether the graph hold is lifted.

Everything else in #376 is Jeeves' execution, in Jeeves' order, with Jeeves' evidence recorded on the issue.
