"""The public export must read the study scope from the record, not from its nested envelope.

Found by running the audit over the live corpus: every one of 5,827 stored analysis results was
refused as "non-AI26 or unknown project scope" although every document carries
`project_id: "ai26"`. The check looked at `document["result"]`, the nested analysis envelope, which
does not repeat the scope. Strictness was right; the path was wrong.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _exporter():
    path = ROOT / "scripts" / "export_ai26_demo_bundle.py"
    spec = importlib.util.spec_from_file_location("demo_exporter_scope", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["demo_exporter_scope"] = module
    spec.loader.exec_module(module)
    return module


exporter = _exporter()


def _stored(project_id: str | None = "ai26") -> dict:
    """The shape the pipeline actually writes: scope at the top, analysis nested under `result`."""
    document = {
        "source_url": "https://example.invalid/a",
        "result": {
            "role": "public",
            "public_identity": "public_role_only",
            "arena": "parliamentary",
            "content": {"title": "t", "text": "a body long enough to be a record"},
            "analysis": {"summary": "s"},
        },
    }
    if project_id is not None:
        document["project_id"] = project_id
    return document


def test_a_real_record_is_published_rather_than_refused() -> None:
    row = exporter.public_record(_stored())
    assert row is not None
    assert row["project_id"] == "ai26"
    assert row["content"]["text"].startswith("a body")


def test_a_foreign_scope_is_still_refused() -> None:
    with pytest.raises(ValueError, match="non-AI26"):
        exporter.public_record(_stored("ep24"))


def test_an_unscoped_record_is_still_refused() -> None:
    with pytest.raises(ValueError, match="non-AI26"):
        exporter.public_record(_stored(None))


def test_a_nested_copy_of_another_study_is_refused() -> None:
    document = _stored()
    document["result"]["project_id"] = "ep24"
    with pytest.raises(ValueError, match="non-AI26"):
        exporter.public_record(document)
