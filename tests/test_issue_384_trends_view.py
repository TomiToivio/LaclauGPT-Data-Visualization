"""The trend page must not say more than Analysis's verdict allows (#384).

Analysis publishes a comparison *with a verdict* (#602, `agent_trends`). The failure this module
guards against is a dashboard that renders the numbers and drops the caveat: "AI rose 9.8 points"
next to a `coverage_confounded` verdict reads as a finding, and a reader who only sees the table
will believe it. The measured case that motivated this — a 2.6 %→12.5 % "rise" in a window whose
daily volume fell by a third — is exactly the shape that must not be presented as movement.

These tests pin: the verdict chooses the sentence, unknown verdicts and statuses are refused rather
than displayed, and the rows are the published numbers (percentages for display, no recomputation).
"""

from __future__ import annotations

import json

import pytest

from laclaugpt_visualization.ai26_trends import (
    TrendReportError,
    headline,
    load_trend_report,
    parse_trend_report,
    provenance_line,
    table_rows,
)


def _payload(verdict: str = "comparable", status: str = "rising") -> dict:
    return {
        "verdict": verdict,
        "windows": {
            "current": {
                "start": "2026-11-30T00:00:00+00:00",
                "end": "2026-12-01T00:00:00+00:00",
                "records": 24,
                "records_per_day": 24.0,
            },
            "baseline": {
                "start": "2026-11-23T00:00:00+00:00",
                "end": "2026-11-30T00:00:00+00:00",
                "records": 264,
                "records_per_day": 37.71,
            },
        },
        "labels": [
            {
                "label": "AI",
                "current_count": 3,
                "baseline_count": 7,
                "current_share": 0.125,
                "baseline_share": 0.0265,
                "share_change": 0.0985,
                "status": status,
                "note": "",
            }
        ],
        "warnings": ["volume fell 36.4 %"],
    }


def test_the_verdict_chooses_the_sentence():
    sentences = {
        verdict: headline(parse_trend_report(_payload(verdict=verdict)))
        for verdict in ("comparable", "coverage_confounded", "sparse", "insufficient_history")
    }
    assert len(set(sentences.values())) == 4
    assert "may be described as movement" in sentences["comparable"]
    assert "not evidence of discursive movement" in sentences["coverage_confounded"]
    assert "no trend is claimed" in sentences["sparse"]
    assert "nothing to compare" in sentences["insufficient_history"]


def test_a_coverage_confounded_report_never_reads_as_movement():
    """The sentence must not contain the vocabulary of movement, in any order."""
    text = headline(parse_trend_report(_payload(verdict="coverage_confounded"))).casefold()
    for word in ("rose", "increased", "grew", "surged", "movement toward"):
        assert word not in text


@pytest.mark.parametrize(
    "verdict", ["", "significent", "COMPARABLE", "trending", "coverage-confounded"]
)
def test_an_unknown_verdict_is_refused(verdict):
    with pytest.raises(TrendReportError, match="verdict"):
        parse_trend_report(_payload(verdict=verdict))


@pytest.mark.parametrize("status", ["", "up", "RISING", "significant"])
def test_an_unknown_label_status_is_refused(status):
    with pytest.raises(TrendReportError, match="status"):
        parse_trend_report(_payload(status=status))


def test_an_incomplete_window_is_refused():
    payload = _payload()
    del payload["windows"]["baseline"]["records"]
    with pytest.raises(TrendReportError, match="baseline window"):
        parse_trend_report(payload)


def test_missing_windows_are_refused():
    payload = _payload()
    del payload["windows"]
    with pytest.raises(TrendReportError, match="windows"):
        parse_trend_report(payload)


def test_rows_are_the_published_numbers_as_percentages():
    rows = table_rows(parse_trend_report(_payload()))
    assert rows == [
        {
            "label": "AI",
            "status": "rising",
            "current": 3,
            "baseline": 7,
            "current share": 12.5,
            "baseline share": 2.65,
            "change (pts)": 9.85,
            "note": "",
        }
    ]


def test_the_provenance_line_names_both_windows_and_their_denominators():
    line = provenance_line(parse_trend_report(_payload()))
    assert "2026-11-30" in line and "24 records" in line
    assert "2026-11-23" in line and "264 records" in line


def test_a_payload_with_no_labels_is_a_valid_report():
    payload = _payload(verdict="sparse")
    payload["labels"] = []
    report = parse_trend_report(payload)
    assert table_rows(report) == []
    assert "no trend is claimed" in headline(report)


def test_an_unreadable_file_is_a_report_error_not_a_crash(tmp_path):
    path = tmp_path / "trends.json"
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(TrendReportError, match="unreadable"):
        load_trend_report(path)
    with pytest.raises(TrendReportError):
        load_trend_report(tmp_path / "missing.json")


def test_a_published_file_round_trips(tmp_path):
    path = tmp_path / "trends.json"
    path.write_text(json.dumps(_payload(verdict="coverage_confounded")), encoding="utf-8")
    report = load_trend_report(path)
    assert report.verdict == "coverage_confounded"
    assert report.labels[0].label == "AI"
    assert report.warnings == ("volume fell 36.4 %",)
