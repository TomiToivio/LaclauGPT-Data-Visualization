# AI26 source-record contract: what the visualization adapters keep (#423)

An audit of the four paths a stored record takes through this repository, and the tests that now
pin the behaviour. Nothing here changes production behaviour: the finding is that the adapters are
already additive, and the risk was that nothing prevented a future refactor from making them lossy.

## 1. `ai26_database.py` — the live Mongo reader

`_merge_record` copies the base document and overlays the analysis document, skipping only `_id`:

```python
merged = dict(base)
for key, value in analysis.items():
    if key == "_id":
        continue
    ...
    merged[key] = value
```

Nested `source` / `record` / `collected_record` mappings are merged with `setdefault`, so a field
the analysis layer adds cannot overwrite what collection wrote. **No allowlist, nothing dropped.**

The one deliberate removal is `_id` in `frame_from_records`: a backend identifier is not record
identity, and exposing it would tie a row to a private store.

## 2. `canonical.py` — reconstruction

`reconstruct_canonical` starts from `dict(record)` and only *adds* to it: it defaults the eight
known sections, decodes JSON-encoded ones, and backfills `source_url` from `source_uri` for 1.0
records. Unknown top-level and unknown nested keys pass through untouched.

`unwrap_envelope` is the one place where a merge decision could lose data, and it is explicit about
it: the nested canonical record wins for canonical fields, the envelope supplies identity
(`source_url`, `run_id`, `created_at`), and the envelope's own `provenance` mapping is preserved as
`transport_provenance` rather than being discarded — because a worker's transport provenance and the
record's canonical evidence provenance are different objects.

**Nullable metadata.** `_decode_json` returns `{}`/`[]` only for missing or unparseable values. A
stored `None` inside a decoded section stays `None`: `{"metadata": None}` survives reconstruction as
`None`, which matters because "no value was recorded" and "an empty object was recorded" are
different statements about a source.

## 3. `data.py` — the frame view

`_normalize_record` dispatches to the canonical flattener, the Phase 0 adapter or the EP24 adapter,
and returns the record unchanged when none of them claims it. `frame_from_records` copies each
document and pops `_id` only. `normalize_frame` is a projection: it adds `_LIST_COLUMNS` defaults and
parses timestamps, but it builds a new frame from `to_dict`, so the caller's records are not mutated.

## 4. `scripts/export_ai26_demo_bundle.py` — the public export

This is the only lossy path, and it is lossy on purpose, in two layers:

- **An allowlist** chooses which top-level `source` / `content` / `analysis` keys may leave
  (`ALLOWED_SOURCE`, `ALLOWED_CONTENT`, `ALLOWED_ANALYSIS`).
- **A recursive prune** (`prune_private`) removes `object_id`, `relation_id`, `evidence_ids`,
  `evidence_id`, `provenance_id`, `review_status`, `codebook_refs`, `metadata` and raw refs from
  *inside* nested discourse objects, because the allowlists only govern the top level — without it
  every `analysis.affects[]` entry still carried review state and evidence handles.
- **A fail-closed check** (`collect_public_violations` + `PRIVATE_ID_SIGNATURE`) inspects the emitted
  payload for `ev:`/`prov:` handles and private keys, so a new field that slips past the allowlist
  fails the run rather than reaching the bundle.

Records never emitted: `raw_capture`, `provenance`, `review`, `model_runs`, `plugin_results`,
`source_native_ids`, `media_references`, and anything credential-shaped.

Identity is handled by arena, not by declaration: a record whose arena includes `grassroots` has
`author`, `author_fullname` and even the preserved `source_url` replaced with `anon:<sha256[:10]>`.
A declaration (`public_identity="public_role_only"`) is a promise; the arena is a measurement.

## Tests added

`tests/test_issue423_contract_roundtrip.py` — 11 cases:

| Property | Test |
|---|---|
| unknown top-level field survives | `test_unknown_top_level_field_survives_reconstruction` |
| unknown nested field survives | `test_unknown_nested_field_survives_reconstruction` |
| reconstruction does not mutate the input | `test_reconstruction_does_not_mutate_the_input` |
| a stored `null` stays `null` | `test_a_stored_null_is_preserved_rather_than_filled_in` |
| JSON sections decode; missing defaults | `test_json_encoded_sections_are_decoded_and_missing_ones_default` |
| envelope identity kept, transport provenance separate | `test_envelope_identity_is_kept_and_transport_provenance_is_separate` |
| flattening leaves the nested record intact | `test_flattening_keeps_the_nested_record_intact` |
| no private key at any level | `test_public_record_drops_every_private_key` |
| no private key inside nested objects | `test_public_record_drops_private_keys_inside_nested_analysis_objects` |
| no `ev:`/`prov:` handle in the payload | `test_public_record_carries_no_evidence_or_provenance_handle` |
| grassroots pseudonymised, public role preserved | `test_a_grassroots_author_is_pseudonymised_and_a_public_role_author_is_not` |

## What is not covered, stated rather than implied

- The tests use synthetic fixtures only. No production record was read, exported or migrated.
- EP24 backward compatibility is exercised through `adapt_ep24`'s existing tests, not extended here;
  the legacy columns are asserted only to the extent that flattening a canonical record still emits
  them.
- A Mongo round trip is not tested (no database in CI). The merge logic is tested as a pure function,
  which is the part where field loss would happen.
