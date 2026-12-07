"""The graph explorer page renders, and keeps its evidence and export affordances (#410).

`_graph_explorer_page` was the longest function in `app.py` (133 lines) and had no test of its own: the
existing graph tests exercise the helpers in `graph_explorer.py`, so the page body could be rearranged —
or broken — without anything noticing. This renders the page through Streamlit's own test harness, with a
synthetic frame, and pins what a researcher relies on:

* the page renders without an exception;
* the visible-subgraph export is offered exactly once, and only when there is a graph;
* the disclaimer that layout is not evidence is present;
* an empty filter result says so instead of drawing an empty chart.

The refactor kept the widget order and keys, so this test is a behaviour guard, not a rendering snapshot.
"""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

SRC = Path(__file__).resolve().parents[1] / "src"


def _record(index: int) -> dict:
    return {
        "schema_version": "1.0.0",
        "project_id": "ai26",
        "source_url": f"https://example.test/{index}",
        "source": {
            "platform": "x",
            "author": "alice" if index == 1 else "bob",
            "created_at": f"2026-11-0{index}T00:00:00Z",
            "collected_at": f"2026-11-0{index}T01:00:00Z",
        },
        "content": {"title": f"T{index}", "text": "AI policy"},
        "analysis": {
            "summary": f"S{index}",
            "relations": [
                {
                    "source": "alice" if index == 1 else "bob",
                    "target": "OpenAI",
                    "relation_type": "criticises",
                    "evidence_refs": [f"e{index}"],
                }
            ],
        },
    }


def _page_app(tmp_path: Path, *, records: bool = True) -> AppTest:
    """A script that renders only the graph explorer page, over a synthetic frame."""
    rows = repr([_record(1), _record(2)]) if records else "[]"
    script = tmp_path / "graph_page.py"
    script.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(SRC)!r})\n"
        "import pandas as pd\n"
        "from laclaugpt_visualization import app\n"
        "from laclaugpt_visualization.data import normalize_frame\n"
        f"RECORDS = {rows}\n"
        "app._graph_explorer_page(normalize_frame(pd.DataFrame(RECORDS)))\n",
        encoding="utf-8",
    )
    return AppTest.from_file(str(script), default_timeout=60).run()


def test_the_graph_explorer_renders_with_its_export_and_disclaimer(tmp_path: Path) -> None:
    page = _page_app(tmp_path)

    assert not page.exception, page.exception
    assert not page.error
    markdown = " ".join(block.value for block in page.markdown)
    assert "knowledge graph explorer" in markdown
    captions = " ".join(block.value for block in page.caption)
    assert "navigational aids only" in captions
    assert len(page.get("download_button")) == 1


def test_an_empty_frame_offers_no_export(tmp_path: Path) -> None:
    """With nothing to show, the page says so and does not offer a download of emptiness."""
    page = _page_app(tmp_path, records=False)

    assert not page.exception, page.exception
    assert len(page.get("download_button")) == 0
    info = " ".join(block.value for block in page.info)
    assert "No graph nodes match" in info
