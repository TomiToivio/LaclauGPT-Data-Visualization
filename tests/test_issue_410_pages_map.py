"""The README page map must describe the repository that exists (#410).

A hand-maintained map of a moving repository is wrong within a week, and the reader who trusts it wastes
an hour in a file that no longer contains the page. Three things are pinned here:

* every page entry names a file that exists;
* every named entry point still exists in that file, with the name the map gives;
* the README block is exactly what `page_index.render_markdown()` produces — regenerating it is the only
  way to change it, so a hand edit that drifts fails a test instead of misleading a reader.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from laclaugpt_visualization.page_index import (
    AI26_PAGES,
    DIRECTORY_GUIDE,
    END_MARKER,
    START_MARKER,
    all_pages,
    render_markdown,
)


def test_the_readme_block_is_generated_not_hand_written() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.find(START_MARKER)
    end = readme.find(END_MARKER)

    assert start >= 0 and end > start, "README lost its pages-map markers"
    assert readme[start : end + len(END_MARKER)] == render_markdown()


def test_the_check_mode_agrees_with_the_written_block() -> None:
    """`--check` is what CI and a reviewer run; it must pass on a freshly written README."""
    result = subprocess.run(
        [sys.executable, "tools/pages_map.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("page", all_pages(), ids=lambda page: page.label)
def test_every_mapped_file_exists(page) -> None:
    assert (ROOT / page.file).is_file(), f"{page.label} points at a file that does not exist"


@pytest.mark.parametrize("page", [p for p in all_pages() if p.entry], ids=lambda page: page.label)
def test_every_mapped_entry_point_exists_in_its_file(page) -> None:
    """Parsed, not imported: several entry points call Streamlit at import time."""
    tree = ast.parse((ROOT / page.file).read_text(encoding="utf-8"))
    defined = {
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    assert page.entry in defined, f"{page.label}: {page.entry!r} is not defined in {page.file}"


def test_the_workbench_tabs_match_the_map() -> None:
    """Every workbench tab the app mounts is in the map — the drift a reader would notice first."""
    app_source = (ROOT / "src/laclaugpt_visualization/app.py").read_text(encoding="utf-8")
    mounted = {
        name
        for name in (
            "_monitor_page",
            "_review_page",
            "_explore_page",
            "_graph_explorer_page",
            "_timeline_map_page",
            "_reports_page",
            "_research_data_page",
            "_live_status_page",
            "_plugin_library_page",
            "_ep24_improved_page",
        )
        if "pages = [" in app_source and name in app_source
    }
    mapped = {page.entry for page in all_pages() if page.entry}

    assert mounted <= mapped, f"tabs mounted by app.py are missing from the map: {mounted - mapped}"


@pytest.mark.parametrize(("path", "purpose"), DIRECTORY_GUIDE, ids=lambda value: str(value)[:30])
def test_every_directory_in_the_guide_exists(path: str, purpose: str) -> None:
    assert (ROOT / path).exists(), f"the README guide names {path}, which does not exist"
    assert purpose.strip(), f"{path} has no description"


def test_ai26_page_map_matches_dashboard_tabs():
    """The active page map names the actual page functions and tab labels."""
    tree = ast.parse((ROOT / "src/laclaugpt_visualization/ai26_dashboard.py").read_text())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
    tab_names = next(
        node.value for node in ast.walk(run)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "tab_names" for target in node.targets)
    )
    labels = ast.literal_eval(tab_names)
    assert [page.label for page in AI26_PAGES] == labels + ["Cyborg Theorist"]
    called = {
        node.func.id for node in ast.walk(run)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {page.entry for page in AI26_PAGES} <= called
    for page in AI26_PAGES:
        assert f"]({page.file})" in render_markdown()
