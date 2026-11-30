"""The demo bundle path must be configurable the way the handover documents it (#342).

Found by loading a demo copy in a real browser: the page rendered correctly — banner, revision,
read-only caveat — and then said *"No demo bundle loaded"* although a bundle had been built and
pointed at. Two documented names existed for one setting and the loader only accepted one shape:

- ``deploy/ai26-demo.env.example`` told the operator to set ``LACLAUGPT_VIS_BUNDLE_DIR`` to the
  release **directory** — a variable no code read, so the value vanished;
- the systemd unit set ``LACLAUGPT_VIS_DEMO_BUNDLE`` to the **file** ``.../records.jsonl``.

An operator following the sanitized example therefore got an empty demo that looks healthy. These
tests pin both names and both shapes, and pin the refusal when the bundle is genuinely absent.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from laclaugpt_visualization.ai26_dashboard import _demo_frame  # noqa: E402
from laclaugpt_visualization.config import Settings  # noqa: E402

_VARIABLES = (
    "LACLAUGPT_VIS_DEMO_BUNDLE",
    "LACLAUGPT_VIS_BUNDLE_DIR",
    "LACLAUGPT_VIS_DEMO_MODE",
    "LACLAUGPT_VIS_DEMO_SOURCE",
)


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch, tmp_path):
    for name in _VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def _bundle(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    records = directory / "records.jsonl"
    records.write_text(
        '{"source_url": "https://example.org/a", "source": {"platform": "web"},'
        ' "content": {"text": "a synthetic record"}, "analysis": {}}\n',
        encoding="utf-8",
    )
    return records


def test_the_documented_name_is_read(monkeypatch, tmp_path):
    records = _bundle(tmp_path / "current")
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_BUNDLE", str(records))

    assert Settings().demo_bundle == records


def test_the_directory_name_is_still_read(monkeypatch, tmp_path):
    """The name in the previously shipped example must not silently resolve to nothing."""
    directory = tmp_path / "current"
    _bundle(directory)
    monkeypatch.setenv("LACLAUGPT_VIS_BUNDLE_DIR", str(directory))

    assert Settings().demo_bundle == directory


def test_a_directory_containing_the_bundle_is_enough(monkeypatch, tmp_path):
    """An operator may point at the release directory instead of the file inside it."""
    directory = tmp_path / "current"
    _bundle(directory)
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_BUNDLE", str(directory))

    frame = _demo_frame(Settings())

    assert frame is not None and len(frame) == 1


def test_the_file_itself_is_enough(monkeypatch, tmp_path):
    records = _bundle(tmp_path / "current")
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_BUNDLE", str(records))

    frame = _demo_frame(Settings())

    assert frame is not None and len(frame) == 1


def test_a_directory_without_the_bundle_is_still_missing(monkeypatch, tmp_path):
    """Tolerance about the shape must not turn into tolerance about the source."""
    empty = tmp_path / "current"
    empty.mkdir()
    monkeypatch.setenv("LACLAUGPT_VIS_DEMO_BUNDLE", str(empty))

    assert _demo_frame(Settings()) is None


def test_no_configuration_means_no_frame(monkeypatch, tmp_path):
    _bundle(tmp_path / "demo")
    # data_dir defaults to ./data, so nothing is configured and nothing may be found.
    assert _demo_frame(Settings()) is None
