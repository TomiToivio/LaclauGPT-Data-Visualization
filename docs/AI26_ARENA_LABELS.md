# AI26 arena labels and the publication boundary (Visualization)

Companion to the umbrella contract `schemas/ai26_arena_v1.json` (v1.0.0) in `LaclauGPT`, and to the
Analysis boundary in `laclaugpt_data_analysis/ai26_arena_boundary.py`. This repository **renders** the
stored arena vocabulary; it does not define or assign one.

## Vocabulary

| Stored | Displayed |
|---|---|
| `elites` | Elites |
| `parliamentary` | Parliamentary |
| `grassroots` | Grassroots |
| `unknown` | Unknown |

The umbrella contract keys its arena object with the singular `elite` and declares the plural `elites` as
Collection's stored form (`cross_module.collection`). This repository follows the stored form and treats
`elite` as an alias, so a legacy record renders under the correct label instead of silently becoming
`unknown`.

## Why an unrecognised arena becomes `unknown`

A collector typo must not create a fourth arena that later reads as a finding. Anything not in the
vocabulary is `unknown`, which is a real category, counted separately and never defaulted to a platform,
an author or a hashtag.

## The five dimensions stay apart

`arena`, `geography`, `language`, `actor_type` and `ai_relevance` are returned as separate fields. A Finnish
parliamentary speech is parliamentary, Finnish, a role-holder and AI-relevant — four separate claims, each
needing its own evidence. `dimensions()` fills nothing in from another field.

## Publication boundary — fail-closed

`privacy_reason()` returns the reason a record may not be published with identity:

- `grassroots_participant` — a grassroots record without public-role evidence;
- `unknown_arena` — an unknown arena, treated as restricted;
- `None` — publishable.

Only an explicit `public_role_evidence: true` flag counts as evidence of a public role. A declared
`actor_type`, a verified-looking display name, a platform badge or a follower count are not evidence and are
not read. `public_projection()` then **removes** identifying fields rather than blanking them, and records
the reason under `withheld`, so a blank cell is never mistaken for "no data".

Identifying fields include quotations and excerpts: a distinctive searchable sentence is a
re-identification route, which is why the contract requires assessing re-identification risk before
publishing a quotation.

Non-identifying analytical fields survive the projection. The boundary protects people; it is not a reason
to make the public data useless.

## Tests

`tests/test_issue_444_arena_boundary.py` encodes the five required cases as records — ordinary citizen,
official group account, overlap, unknown, irrelevant — plus the alias, the five-dimension separation and the
quotation rule.
