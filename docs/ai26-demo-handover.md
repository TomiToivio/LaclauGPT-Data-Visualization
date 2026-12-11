# AI26 public demo — handover runbook (issue #342)

A copy of the AI26 dashboard for a public, read-only demonstration. This runbook builds, installs, updates and
rolls back **one** copy; repeating it with different settings gives a second, independent one. Nothing here
touches the development service: no copy writes to it and no step requires access to its host.

The two artefacts:

| Artefact | What it is | Built by |
| --- | --- | --- |
| Application release | the dashboard code, units, scripts and docs, with a manifest and checksum | `scripts/build_ai26_demo_app_release.py` |
| Data bundle | `records.jsonl`, optional `graph.json`, `manifest.json` with per-file SHA-256, counts and an as-of stamp | `scripts/export_ai26_demo_bundle.py` |
| Installer | verifies the bundle, switches `current` only after checks and a health check, rolls back on failure | `scripts/update_ai26_demo_release.sh` |

## 1. Build the application release

```bash
python scripts/build_ai26_demo_app_release.py --out dist
sha256sum -c dist/ai26-demo-app-<version>.tar.gz.sha256
python scripts/build_ai26_demo_app_release.py --check dist/ai26-demo-app-<version>.tar.gz
```

The manifest records the source commit, build date, the Python version used, the platform, the dashboard
schema version, every member with its SHA-256 and the archive checksum. The archive ships
`requirements-lock.txt` and `uv.lock`; installs use the hash-enforced lock, not open dependency ranges. The
archive carries no `.env` file, no
tests, no virtualenv, no caches and no data — a release that quietly included a host's environment file would
be the worst artefact to hand over, so the builder refuses rather than warns. It also omits the research
workbench `pages/` directory: the public copy has only the inline Explore, Networks and Records views, and
Streamlit cannot advertise or reach a page that is not in the archive.

## 2. Build the data bundle

```bash
# A small invented dataset: proves the packaging and lets a copy be smoke-tested before any approval.
python scripts/export_ai26_demo_bundle.py --synthetic --output dist/bundle-synthetic

# The approved scope. The second flag is the operator recording that this exact scope is approved for
# public release, not ceremony.
python scripts/export_ai26_demo_bundle.py --from-mongo --approve-scope \
    --output dist/bundle-<date>
```

The bundle is AI26 only: EP24 and every other project are refused rather than filtered. It keeps an explicit
allowlist of fields and the canonical source URL and timestamps; raw payloads, provenance internals, review
state, native ids and media references stay private.

The exporter reads the same store the dashboard reads: `LACLAUGPT_MONGODB_URI` / `_DATABASE` and the
dashboard's `LACLAUGPT_VIS_MONGODB_URI` / `_DATABASE` are both accepted, but **a partial family is refused
and conflicting values fail closed**. If both families are set they must name the same database; the
exporter does not silently prefer one. This matches `_mongo_target_from_env()`; configure one complete
family and verify the resolved target before exporting.

**Platform scope is part of the approved corpus.** The default covers all currently identified AI26
platforms: arXiv, Bluesky, Mastodon, OpenAlex, podcast, Reddit, RSS, web, X and YouTube.
`--platforms` explicitly names the permitted record platforms; include `unknown` to approve unidentified
legacy rows. A capped `--limit` Mongo export is refused: a public bundle is always uncapped within
its approved scope. The manifest records `platforms_requested`, observed `platforms` and
`dropped_records`; the README repeats the requested scope. Real graph exports remain held pending independent AI26-only provenance verification.

## 3. Install one copy

```bash
tar -xzf ai26-demo-app-<version>.tar.gz
cd ai26-demo-app && bash scripts/install_ai26_demo_runtime.sh
cp deploy/ai26-demo.env.example deploy/ai26-demo.env      # fill in; never commit
# Set LACLAUGPT_VIS_RELEASE_SHA to the source_commit in the application manifest.

# First install and every later update use the same command.
scripts/update_ai26_demo_release.sh \
    --bundle <path to bundle> --manifest-sha256 <authenticated-manifest-digest> --root /srv/ai26-demo-01 \
    --service ai26-demo-01.service --health-url http://127.0.0.1:8600/_stcore/health
```

Each installation owns three things, and two installations must differ in all three: `LACLAUGPT_VIS_INSTANCE`,
`LACLAUGPT_VIS_ROOT` (its releases and `current`) and `LACLAUGPT_VIS_SERVER_PORT`. A copy reads only its own
root; there is no shared cache and nothing writes back to another copy.

The installer stages into `releases/<stamp>`, verifies every checksum in the manifest, switches `current`,
restarts the service and polls the health endpoint. If any step fails it restores the previous `current` and
exits non-zero, so a failed update never leaves a half-switched copy.

## 4. Verify

Open the copy in a browser, not only the health endpoint. A healthy public demo shows the banner
**"Public demonstration of non-official AI26 research · read-only"**, the deployed revision, the
data-as-of line, and exactly three tabs — **Explore**, **Networks**, **Records**. It also carries a closed
**"About this demo"** expander (`demo_about.py`, #244): the project description, the dataset scope read from
the bundle's own manifest, the boundary statement, and links to the methods site, the source repository and
the data publication policy. If the expander reports that the bundle does not record its own scope, the
bundle is missing a readable `manifest.json` — fix the bundle rather than the page. A rendered page
that still shows a research sidebar (*DNA*, *SNA*, *Control Plane*, *Graph Context Explorer*,
*Deploy*) is not a broken guard — it is a copy started from a **source checkout**, whose `pages/`
directory Streamlit advertises automatically. Run the copy from the release archive: the archive
omits `pages/` entirely, so a navigation entry cannot exist. The pages themselves refuse to open in
demo mode either way, but a public demo should not advertise them.

```bash
curl -fsS http://127.0.0.1:8600/_stcore/health
python scripts/build_ai26_demo_app_release.py --check dist/ai26-demo-app-<version>.tar.gz
```

Then, in a browser: the overview renders with the bundle's record count, the filters narrow it, the networks
view loads the published graph (never an upload), and the experimental layers are labelled experimental. A
copy must show no research-only view, no raw graph download and no row-level evidence table — that is what
demo mode enforces server-side, not what a URL happens to hide.

## 5. Rollback

```bash
# Point the copy at the previous release and restart. The previous directory is never deleted by the updater.
ln -sfn releases/<previous stamp> /srv/ai26-demo-01/current
systemctl --user restart ai26-demo-01.service
curl -fsS http://127.0.0.1:8600/_stcore/health
```

## 6. What this runbook deliberately does not cover

- **The development host.** No step here reaches it, needs its paths, or changes its service.
- **Credentials.** They are handed over outside the repository, live only in the copy's own environment file,
  and are never part of a release or a bundle.
- **A second copy's port or data.** Install with a different instance name, root and port; nothing else changes.
- **Live verification on the public server.** Building and installing are verified here; the public service is
  the operator's to verify and record.

## 7. Verification status of this runbook

The build, checksum verification, installer dry-run, tampered-bundle refusal and two-copy isolation are covered
by tests in this repository. Installing on the target public host, and serving the real approved dataset there,
are operator steps and are not claimed here.


## Issue #366: deployment hold

No real snapshot transfer or public promotion is authorized until the owner records the
public-display decision, Laskin proves AI26-only collection isolation and Jeeves independently
audits the exact received artifact. Public live mode and real graph export are disabled pending
separate approval and verified provenance. Never supply primary Mongo credentials to the public host.

The exporter requires complete matching Mongo aliases (if both are set), explicit
`AI26_EXPORT_PROJECT=ai26`, `AI26_EXPORT_DATABASE` matching the configured database,
and `AI26_EXPORT_COLLECTIONS=ai26__records,ai26__analysis_results`. These declarations
are not proof of actual permissions or collection isolation. The operator must document that
proof separately; do not access EP24 to establish it.

Use only an independently authenticated manifest digest and an approved exact application commit.
The receiving verifier checks every record and rejects unknown scope, nested private keys,
unexpected artifacts, digest/count mismatches and replayed generations. Rollback remains manual
for older snapshots; failed health checks restore the previous release. The lock targets Linux
x86-64 and Python 3.12. Recompile with uv pip compile and review changes before refreshing the
pyproject digest. Do not use editable installs in production.

Threats: a compromised public host must not reach research networks or hold research credentials;
a compromised transfer must not replace the independently authenticated digest; stale or replayed
snapshots must be refused. The sample unit limits memory/CPU/tasks and permits loopback networking
only. Actual host proxy limits, load/concurrency tests, authenticated transfer channel, independent
artifact audit, application release promotion and legal/ethics sign-off remain outstanding.
