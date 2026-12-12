"""Tests for the dataset browser domain (issue #346, increment 4)."""

from __future__ import annotations

import pandas as pd
import pytest

from laclaugpt_visualization.admin_datasets import (
    DEFAULT_PAGE_SIZE,
    EXPORTABLE_COLUMNS,
    MAX_EXPORT_ROWS,
    ExportError,
    DatasetProfile,
    export_columns,
    export_csv,
    export_jsonl,
    page_count,
    page_slice,
    profile_dataframe,
    write_export,
)


def make_frame(n: int = 200) -> pd.DataFrame:
    rows = []
    for i in range(n):
        rows.append(
            {
                "source_url": f"https://example.com/{i % 5}",
                "country": "FI" if i % 2 == 0 else "US",
                "author_username": f"user{i % 10}",
                "source_type": "social",
                "entity_name": f"entity{i}",
                "analysis_status": "done" if i % 3 != 0 else None,
                "signifiers": "populism" if i % 2 == 0 else None,
                "whisper_transcript": "text" * (i + 1),
                "review_status": "pending",
            }
        )
    return pd.DataFrame(rows)


class TestProfile:
    def test_profile_shape(self):
        profile = profile_dataframe(make_frame(200))
        assert isinstance(profile, DatasetProfile)
        assert profile.rows == 200
        assert any(c.name == "source_url" for c in profile.columns)
        assert any(c.name == "entity_name" for c in profile.columns)

    def test_stage_completeness_rates(self):
        profile = profile_dataframe(make_frame(100))
        stage = next(s for s in profile.stages if s.stage == "signifiers")
        assert stage.complete == 50  # i % 2 == 0 rows
        assert stage.missing == 50
        assert stage.rate == pytest.approx(0.5)

    def test_analysis_counts(self):
        profile = profile_dataframe(make_frame(100))
        assert "done" in profile.analysis_counts
        assert "unknown" in profile.analysis_counts  # None -> unknown

    def test_duplicate_source_urls(self):
        profile = profile_dataframe(make_frame(200))
        # 5 distinct URLs across 200 rows -> 195 duplicated occurrences
        assert profile.duplicate_source_urls == 195


class TestPagination:
    def test_page_slice_bounds(self):
        frame = make_frame(200)
        assert len(page_slice(frame, page=1)) == DEFAULT_PAGE_SIZE
        assert len(page_slice(frame, page=2)) == DEFAULT_PAGE_SIZE
        assert len(page_slice(frame, page=3)) == 0

    def test_page_slice_caps_page_size(self):
        frame = make_frame(200)
        # cap is 500, but the frame only has 200 rows
        assert len(page_slice(frame, page=1, page_size=1000)) == 200

    def test_page_slice_rejects_zero(self):
        with pytest.raises(ValueError):
            page_slice(make_frame(10), page=0)

    def test_page_count(self):
        assert page_count(make_frame(200)) == 2
        assert page_count(make_frame(250)) == 3
        assert page_count(make_frame(0)) == 1


class TestExport:
    def test_export_columns_defaults(self):
        frame = make_frame(5)
        columns = export_columns(frame)
        assert "source_url" in columns
        assert "signifiers" in columns

    def test_export_refuses_non_allowlisted(self):
        frame = make_frame(5)
        with pytest.raises(ExportError, match="not in export allowlist"):
            export_columns(frame, requested=["entity_name"])

    def test_export_refuses_missing(self):
        frame = make_frame(5)
        with pytest.raises(ExportError, match="not in frame"):
            export_columns(frame, requested=["no_such_column"])

    def test_export_csv_bounded(self):
        frame = make_frame(1000)
        csv_text = export_csv(frame, max_rows=100)
        assert csv_text.count("\n") == 101  # header + 100 rows

    def test_export_csv_honors_allowlist(self):
        frame = make_frame(10)
        with pytest.raises(ExportError):
            export_csv(frame, requested=["entity_name"])

    def test_export_jsonl_roundtrip(self):
        frame = make_frame(10)
        jsonl = export_jsonl(frame)
        assert jsonl.count("\n") == 10

    def test_write_export(self, tmp_path):
        frame = make_frame(50)
        out = tmp_path / "export.csv"
        rows = write_export(frame, out)
        assert rows == 50
        assert out.exists()
        assert out.stat().st_size > 0

    def test_export_constant(self):
        assert MAX_EXPORT_ROWS >= 1000
        assert "source_url" in EXPORTABLE_COLUMNS