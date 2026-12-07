"""The Researcher Review page renders, and keeps its evidence and save affordances (#410).

`_review_page` was the longest function left in `app.py` (111 lines) after the graph explorer was split,
and — like that page — it had no rendering test. `test_issue_410_review_fields.py` covers the field list,
not the page.

This renders the page through Streamlit's `AppTest` with a synthetic canonical record and a stub review
store, so nothing is written anywhere:

* the record header is the record's own summary;
* each evidence heading appears only when the record carries that modality;
* the Save review control exists, and no save happens merely by rendering;
* a view with no canonical rows says the surface is read-only instead of showing a form that cannot work.
"""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

SRC = Path(__file__).resolve().parents[1] / "src"

RECORD = {
    "schema_version": "1.0.0",
    "project_id": "ai26",
    "source_url": "https://example.test/review/1",
    "source": {
        "platform": "x",
        "author": "alice",
        "created_at": "2026-11-01T00:00:00Z",
        "collected_at": "2026-11-02T00:00:00Z",
    },
    "content": {"title": "A record", "text": "AI policy example"},
    "analysis": {"summary": "A synthetic summary for review", "formations": ["ai safety"]},
}


def _review_app(tmp_path: Path, *, rows: list[dict] | None = None) -> AppTest:
    """Render the review page over ``rows`` with a review store that refuses to write."""
    payload = rows if rows is not None else [RECORD]
    script = tmp_path / "review_page.py"
    script.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(SRC)!r})\n"
        "import pandas as pd\n"
        "from laclaugpt_visualization import app\n"
        "from laclaugpt_visualization.data import normalize_frame\n"
        "\n"
        "class _Store:\n"
        "    def __init__(self, path):\n"
        "        self.path = path\n"
        "    def get(self, source_url):\n"
        "        return None\n"
        "    def save(self, review):\n"
        "        raise AssertionError('rendering must not save a review')\n"
        "\n"
        "app.SQLiteReviewStore = _Store\n"
        f"app._review_page(normalize_frame(pd.DataFrame({payload!r})))\n",
        encoding="utf-8",
    )
    return AppTest.from_file(str(script), default_timeout=60).run()


def test_the_review_page_renders_the_record_and_its_save_control(tmp_path: Path) -> None:
    page = _review_app(tmp_path)

    assert not page.exception, page.exception
    assert not page.error
    assert any("A synthetic summary for review" in block.value for block in page.subheader)
    assert len(page.selectbox) >= 2  # the record selector and the review status
    assert any("Save review" in button.label for button in page.button)


def test_evidence_headings_follow_the_modalities_the_record_actually_has(tmp_path: Path) -> None:
    """No transcript heading on a record that has no transcript; an empty panel reads as a claim."""
    page = _review_app(tmp_path)
    markdown = " ".join(block.value for block in page.markdown)

    assert "Whisper / ASR transcript" in markdown
    assert "Human-readable research report" not in markdown
    assert "OCR" not in markdown


def test_a_view_without_canonical_rows_is_declared_read_only(tmp_path: Path) -> None:
    page = _review_app(tmp_path, rows=[{"phase0_compatibility": True, "source_url": "x"}])

    assert not page.exception, page.exception
    info = " ".join(block.value for block in page.info)
    assert "read-only" in info
    assert not any("Save review" in button.label for button in page.button)
