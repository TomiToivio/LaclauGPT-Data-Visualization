# Study views: one corpus, several projects (#406)

The dashboard was built for one project, AI26. With several projects running (#140) every view has
to answer three questions in a fixed order: **may this viewer see the record**, **is the record a
member of the selected study**, and **what does the view then count**. This page documents the
module that answers them, `src/laclaugpt_visualization/study_scope.py`.

## The four rules

1. **Authorization precedes project filtering.** A record the viewer may not see is removed first.
   Otherwise the size of a union view would disclose how much restricted material exists.
2. **Membership is a verdict, not a keyword.** `yes` includes. `no`, `uncertain` and `not_assessed`
   are visible and reported, never counted as membership. A record with no verdict *for the selected
   study* is **unknown** — a state, not a negative.
3. **One record, one row.** Views are counted by distinct `source_url`: a record that belongs to
   both studies appears once in the union, and repeated discovery events do not multiply it.
4. **Denominators are stated.** Every selection returns the counts a reader needs: records total,
   authorized, in scope, excluded by access, unknown, and per-study member counts.

## Selecting a view

```python
from laclaugpt_visualization.study_scope import select_scope

result = select_scope(
    records, memberships,
    studies=["ai26", "fi27"],
    mode="union",            # "single" | "union" | "intersection"
    authorized=allowed_urls,  # None only when access is already unrestricted
)

result.records          # the rows the view may draw, deduplicated by source_url
result.denominators     # {"records_total": …, "records_in_scope": …, "records_unknown_membership": …}
result.unknown_sources  # explicitly unknown, never silently dropped
result.excluded_by_access
```

`available_scopes(memberships)` lists the studies present in the data, for an opt-in selector.
`scoped_records()` and `scoped_edges()` restrict statements and network edges to a view; an edge is
kept only when **both** endpoints are in scope, because an edge is evidence about two documents.

## What is refused

- an unknown verdict string (`"probably"`), because guessing it would silently change a denominator;
- a membership frame without `verdict`, for the same reason;
- `mode="single"` with two studies, or `mode="union"` with one — the selection and the mode must
  agree;
- any historical or restricted study (`ep24`) in a public projection. It is not a filter to be
  toggled at request time; it is refused, and the error says why.

## Tests

`tests/test_issue_406_study_scope.py` uses the four acceptance fixtures from the design document —
AI-only, FI-only, both, neither — and covers union dedup, intersection, negative verdicts, unknown
membership, access-before-study, historical refusal, scoped statements and edges, selector contents
and denominator arithmetic.

## Not in this slice

The Streamlit controls. A selector is only meaningful once membership records exist in the store;
rendering one now would either do nothing or, worse, show an empty AI26 view because every record
would be unknown. The page wiring follows the data, not the other way round.
