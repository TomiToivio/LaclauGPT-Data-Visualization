# Parliamentary speech display (#404)

A parliamentary speech is not a social-media post, and the dashboard must not treat it as one. This
page records what a speech card shows, where each value comes from, and — more importantly — what
the view refuses to claim.

Pure display logic lives in `src/laclaugpt_visualization/parliamentary_speech.py`. It reads a
canonical record and returns a `SpeechView`. No store is queried, no runtime data is activated, and
no field is inferred: a record that is not a parliamentary speech returns `None` rather than a card
full of empty speech fields.

## Field map

| Card element | Record path | Notes |
|---|---|---|
| identity | `source.source_url` (`urn:fi:eduskunta:speech:…`) | **identity, not a link** |
| verified source link | `source.raw_metadata.official_permalink` | shown only when it is an `http(s)` URL |
| speaker | `raw_metadata.speaker_name`, `speaker_role` | role is the record's, not a guess |
| parliamentary group | `raw_metadata.parliamentary_group` | separate from party |
| party | `raw_metadata.party_candidate` | labelled unverified unless the record says otherwise |
| date | record timestamp / `raw_metadata.date` | never `collected_at`, which is a different fact |
| session, plenary, minutes | `session`, `session_year`, `plenary_number`, `minutes` | |
| formal matter | `content.title` (from `asia.fi.nimeketeksti`) | |
| agenda | `raw_metadata.agenda` | |
| document references | `raw_metadata.document_references` | e.g. `HE 12/2026 vp` |
| original text | `content.text`, `content.language` | Finnish |
| translation | `intermediate.translations[]` or `content.translated_text` | labelled machine translation |
| evidence spans | `analysis.evidence[]` / `analysis.spans[]` | offsets always address the original |
| chair's utterance | `raw_metadata.chair_utterance` | context, never merged into the speech |
| provenance | `text_completeness`, `translation_status`, `debate_context_status`, `query`, `content_revision` | shown as provenance, not as quality |

These names match the collector in the Collection repo (`collectors/eduskunta.py`, #558). If the
collector changes a key, this table and the module change together — a silently missing key would
turn metadata into "not recorded", which reads like an absence of fact rather than a schema drift.

## Four rules, and why each exists

**The URN is identity, not a link.** `urn:fi:eduskunta:speech:PUH 42/2026 vp` looks like a URI and
is one; there is no transcript at that address. `source_link` returns an empty string unless the
record carries a real permalink, so a UI cannot accidentally render a dead link.

**A party from a speech descriptor is unverified.** The collector marks it
`status: speech_descriptor_unverified`. The card shows the label with that marking and adds
`Party is derived from the speech descriptor and is unverified.` A missing party is shown as absent,
never derived from the parliamentary group.

**The chair's utterance is context.** It is kept in its own field and its own card section. Merging
it into the speech would attribute the chair's words to the member.

**Original and translation are one speech.** The translation is displayed beside the original with
its language and provider. Evidence spans are never remapped onto the translation: a quotation is
verified against the language that was actually spoken.

## What the card says it cannot establish

Every card carries cautions drawn from the record, not from the renderer's mood:

- `debate_context_status: keyword_matches_only` → the debate is keyword-matched, not a complete
  debate record;
- no `explicit_reply_target` → replies must not be inferred from adjacency or from common party
  affiliation, and the card says so;
- an unverified party;
- a machine translation;
- the URN-is-not-a-link rule.

## Tests

`tests/test_issue_404_parliamentary_speech.py` — 18 fixture-driven checks, synthetic records only.
They cover recognition by metadata, non-speech returning `None`, URN-versus-permalink, verified and
unverified parties, an absent party, chair separation, translation provenance, untranslated speeches
staying untranslated, keyword context, reply edges, full rendering, and non-mutation of the record.

## Not done yet

- No dashboard page calls `speech_view` yet. The AI26 store holds no parliamentary speeches; wiring a
  page before the data exists would be untested UI, and the issue explicitly says not to activate
  unverified runtime data.
- No translation is generated here: `translation_status: pending` stays visible until the analysis
  stage produces one.
- No aggregate views (party × topic) and no DNA edges across speeches: agreement and antagonism are
  analysis products, not display products.
