# Parliamentary speeches in the AI26 dashboard (#405)

AI26 now contains Finnish plenary speeches collected from the Eduskunta quick-search API (Collection
#558). They are text-only, Finnish, arena `parliamentary`, and their identity is the parliament's own
speech number (`PUH 99/2025/5/1/3`), not a URL.

`speech_presentation.py` turns one canonical row into what a researcher needs to read and cite it, and
`app.py` renders that panel in **Researcher Review** — private dashboard only.

## What the panel shows

| fact | source | when absent |
|---|---|---|
| speech URN | `source_url` (`eduskunta:PUH …`) | the row is not a speech |
| speaker name and person ID | `raw_metadata.speaker_name`, `.speaker_person_id` | `unknown speaker` |
| party | `raw_metadata.party` (both stored shapes) and `.party_code` | `unknown`, never inferred from the name |
| parliamentary group | `.group_name`, else the name after `~` in `.group_id` | `unknown` |
| spoken at | `source_timestamp` (flattened) or `source.created_at` | `not recorded` |
| session, plenary, genre | `.session`, `.plenary`, `.genre_name` | empty, shown as recorded |
| matter and agenda | `.matter{id,title,type}`, `.agenda{item,title}` | `not recorded` |
| official minutes | `.minutes{fi,sv}` — `PTK 99/2025 vp`, `PR 99/2025 rd` | empty |
| official link | only a recorded `http(s)` URL | `not recorded` |
| Finnish text | `content.text` | — |
| English | `content.translated_text` | `pending` when collection says so |
| chair utterance | `raw_metadata.chair` | no chair block |

## Four distinctions the panel refuses to blur

**One speech, not two.** The Finnish text and its English translation are the same source. `speech_key()`
returns the URN, so a translated rendering can never become a second row in a count.

**Party is provisional; group is recorded.** The API reports a group (`PS01~PERUSSUOMALAISTEN
EDUSKUNTARYHMÄ`) and a party descriptor (`ps`). The party name comes from a registry mapping of the group,
which is a lookup rather than something the speech asserts, so it is labelled provisional. An absent
affiliation stays `unknown` — not "no party", and never derived from the speaker's name.

**A permalink is not assembled.** Collection stores identifiers, not links. The panel shows a URL only
when one was actually recorded; otherwise `not recorded`. The minutes identifiers (`PTK`/`PR`) are shown
as citation handles in their own field, because they are useful and they are not URLs.

**The chair is not the speaker.** `chair.text` is a procedural remark by whoever held the chair. It is
rendered in its own block, labelled `belongs_to: chair`, and never merged into the member's text.

## Boundaries

- **The public demo does not render this panel.** `speech_panel_allowed(demo_mode=True)` returns False;
  the demo stays on its approved allowlist (#342/#366).
- **No raw payload.** The panel reads an allowlist of metadata keys; `raw_payload`, `raw_capture` and
  credentials are never read, and `assert_no_raw_payload()` fails the tests if they appear.
- **Context-only speeches are labelled.** A speech flagged `historical`, or spoken after a supplied
  `window_end`, is shown as context only with the reason — it is in the corpus, not in the analysis window.

## Verified

- 24 unit tests (`tests/test_issue_405_speech_display.py`) covering both stored party shapes, the missing
  affiliations, the pending translation, the chair separation, the window and historical labels, and the
  no-payload boundary.
- **Live API shape verified** on 2026-12-01 against `api.eduskunta.fi`: 926 reported matches, first result
  `PUH 99/2025/5/1/3` — Kaisa Garedew, Finns Party, 2025-10-21, 3,398 characters, minutes `PTK 99/2025 vp`
  / `PR 99/2025 rd`. The presentation was corrected to that shape (see below).
- **Not yet verified in the dashboard**: the live AI26 store holds **zero** `eduskunta` records, so no
  speech has been rendered from the corpus. That waits on the Collection collector running on Laskin
  (#558), after which this panel should be checked against a real record end to end.

## What live verification changed

The first version of this module assumed a `party` map of `{"en", "fi"}` and a `group_name`. The live
record carries a resolved descriptor (`party_en`, `party_fi`, `group_key`, `resolved`), an empty
`group_name` with the name inside `group_id`, and the timestamp under `source_timestamp` after DV's
flattening. Three fields would have rendered as `ps`, empty, and `not recorded` — plausible-looking and
wrong. Both shapes are now read, and the live shape has its own tests.
