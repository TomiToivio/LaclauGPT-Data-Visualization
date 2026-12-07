# How an AI26 record reaches the dashboard

Start with [the dashboard](../src/laclaugpt_visualization/ai26_dashboard.py).
The local research dashboard calls `run()`; the public demonstration calls
`run_demo(settings)`. Both use the same presentation functions, but not the
same access privileges. The README links directly to the page implementations.

## Follow one source

1. **Load:** [ai26_database.py](../src/laclaugpt_visualization/ai26_database.py)
   reads the AI26 source and analysis collections in a bounded window via
   `load_ai26_snapshot()`. It joins source/result views and passes them through
   the shared [data.py](../src/laclaugpt_visualization/data.py) normalization.
   Collection-wide storage counts and loaded-window counts are distinct.
   The public demo instead reads its approved local bundle with `_demo_frame()`
   and drops private fields using `public_demo_frame()` before filtering.
   Missing bundles do not fall back to live MongoDB.
2. **Filter:** [ai26_filters.py](../src/laclaugpt_visualization/ai26_filters.py)
   collects the sidebar choices and uses `apply_ai26_filters()` and the
   publication-window and coded-record filters in
   [ai26_networks.py](../src/laclaugpt_visualization/ai26_networks.py).
   For example, a synthetic AI policy source tagged both “ai safety” and
   “accelerationism” can appear under either formation. Filtering selects
   records, never rewrites those labels. Date filters use the publication
   clock in UTC; records without publication dates are excluded from dated views.
3. **Explore:** [ai26_explore_page.py](../src/laclaugpt_visualization/ai26_explore_page.py)
   calls [canonical_explore.py](../src/laclaugpt_visualization/canonical_explore.py)
   to build timelines, label distributions and formation/signifier overlap.
   Inspect the source behind a count using the evidence controls in
   [ai26_research_ux.py](../src/laclaugpt_visualization/ai26_research_ux.py).
   Counts and co-occurrences are descriptive, not proofs of hegemony.
4. **Inspect:** [ai26_records_page.py](../src/laclaugpt_visualization/ai26_records_page.py)
   displays the researcher table and record picker using the same filtered
   frame. Follow `source_url` back to the source; a row number is not its identity.
   Missing evidence is not replaced with invented content.
5. **Graph and export:** [ai26_network_page.py](../src/laclaugpt_visualization/ai26_network_page.py)
   passes the filtered frame and any available upstream artifact to
   `graph_view()` in ai26_networks.py. Limits restrict the preview, not the
   underlying corpus. The private page offers a graph download; the public
   page does not. No network relationship is inferred merely from similar names.
   [ai26_reports_page.py](../src/laclaugpt_visualization/ai26_reports_page.py)
   displays existing local reports rather than generating new analysis.

## Why some code is separate

The page modules define presentation and controls; shared normalization,
filters, graph construction, access policy and database code remain separate
because several pages and non-UI callers need the same rules. The optional
research assistant is guarded by surface policy and is not part of the public
demo. Historical compatibility entry points remain available but are not the
target architecture for AI26.

To verify changes without a live service, run the AI26 page smoke tests in
`tests/test_issue410_ai26_page_smoke.py`. They exercise the real entry script
with synthetic data and assert the distinct public/private tab sets.
