"""Tests for deploy/check-dashboard-content.py (#476).

The probe exists because an HTTP 200 says nothing about whether a page rendered. These tests pin
the three verdicts against three real Streamlit scripts, and pin the environment-file loader,
because a probe that ran with the wrong environment would report on a deployment that does not
exist.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "deploy" / "check-dashboard-content.py"

OK_APP = """
import streamlit as st

st.title("ok")
tab_a, tab_b, tab_c = st.tabs(["Alpha", "Beta", "Gamma"])
with tab_a:
    st.dataframe([{"a": 1}, {"a": 2}])
with tab_b:
    st.metric("records", 1234)
"""

EMPTY_APP = """
import streamlit as st

st.header("nothing here")
st.error("Public live database access is disabled pending separate security approval.")
"""

ERROR_APP = """
import streamlit as st

st.title("boom")
raise RuntimeError("entry point exploded")
"""

ENV_APP = """
import os

import streamlit as st

st.title("env")
st.metric("sentinel", os.environ.get("PROBE_SENTINEL", "missing"))
a, b, c = st.tabs(["one", "two", "three"])
with a:
    st.dataframe([{"a": 1}])
"""


def run(entry: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--entry", str(entry), "--json", *extra],
        capture_output=True,
        check=False,
        text=True,
        timeout=600,
    )


def write_app(tmp_path: Path, name: str, source: str) -> Path:
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return path


def test_rendering_dashboard_is_ok(tmp_path: Path) -> None:
    result = run(write_app(tmp_path, "ok_app.py", OK_APP))
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "ok"
    assert report["tab_count"] == 3
    assert report["tabs"] == ["Alpha", "Beta", "Gamma"]
    assert report["dataframe_count"] >= 1
    assert report["metric_count"] == 1
    assert "reason" not in report


def test_page_without_content_is_empty_not_ok(tmp_path: Path) -> None:
    """The defect this probe was written for: renders, shows an error, delivers nothing."""
    result = run(write_app(tmp_path, "empty_app.py", EMPTY_APP))
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "empty"
    assert report["tab_count"] == 0
    assert report["exceptions"] == []
    assert "disabled" in report["reason"]


def test_exception_is_error_and_keeps_the_message(tmp_path: Path) -> None:
    result = run(write_app(tmp_path, "error_app.py", ERROR_APP))
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "error"
    assert report["exceptions"]
    assert "exploded" in report["exceptions"][0]


def test_environment_file_is_applied_before_the_run(tmp_path: Path) -> None:
    env_file = tmp_path / "dashboard.env"
    env_file.write_text(
        '# comment line\nPROBE_SENTINEL=from-file\nexport PROBE_QUOTED="quoted value"\n\n',
        encoding="utf-8",
    )
    result = run(write_app(tmp_path, "env_app.py", ENV_APP), "--env-file", str(env_file))
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "ok"
    assert report["metrics"]["sentinel"] == "from-file"


def test_missing_entry_is_an_invocation_error(tmp_path: Path) -> None:
    result = run(tmp_path / "does-not-exist.py")
    assert result.returncode == 2
    assert "not found" in result.stderr


def test_thresholds_are_enforced(tmp_path: Path) -> None:
    # Three tabs satisfy the default threshold; the same page fails a stricter one.
    three_tabs = write_app(
        tmp_path,
        "three_tabs.py",
        """
import streamlit as st

a, b, c = st.tabs(["one", "two", "three"])
with a:
    st.dataframe([{"a": 1}])
""",
    )
    assert run(three_tabs).returncode == 0
    stricter = run(three_tabs, "--min-tabs", "5")
    assert stricter.returncode == 1
    assert json.loads(stricter.stdout)["status"] == "empty"


@pytest.mark.parametrize("flag", ["--min-tabs", "--min-dataframes"])
def test_threshold_flags_exist(tmp_path: Path, flag: str) -> None:
    result = run(write_app(tmp_path, "ok_app.py", OK_APP), flag, "1")
    assert result.returncode == 0, result.stderr
