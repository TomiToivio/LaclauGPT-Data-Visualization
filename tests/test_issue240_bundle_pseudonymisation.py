"""The public bundle anonymises ordinary speakers (issue #240, gate 4).

The export builds the artifact served at laclaugpt.site from private AI26 records. An arena
allowlist decides which records are in scope; it does not decide that the person who wrote one is
a public figure. ``public_identity="public_role_only"`` is a declaration the storage contract
already carries, so it cannot be relied on as the anonymiser: before this change a grassroots
handle reached the public bundle verbatim.

These tests pin the boundary: a public-role arena keeps the name, any other arena — including a
mixed one — gets a stable, non-reversible ``anon:`` handle.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _exporter():
    path = ROOT / "scripts" / "export_ai26_demo_bundle.py"
    spec = importlib.util.spec_from_file_location("demo_exporter_240", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["demo_exporter_240"] = module
    spec.loader.exec_module(module)
    return module


exporter = _exporter()

ANON_PATTERN = re.compile(r"^anon:[0-9a-f]{10}$")
NAME = "Example Person"


def _document(arena: str) -> dict:
    return {
        "schema_version": "ai26.record.1.2.0",
        "project_id": "ai26",
        "source_url": "https://example.invalid/post/1",
        "source": {
            "platform": "x",
            "role": "public",
            "public_identity": "public_role_only",
            "relevance": "relevant",
            "arena": arena,
            "author": NAME,
            "author_fullname": NAME,
            "created_at": "2026-12-11T10:00:00Z",
            "language": "en",
        },
        "content": {"text": "A post about AI policy that is long enough to be exported."},
        "analysis": {},
    }


def test_grassroots_author_is_replaced_by_a_stable_handle() -> None:
    first = exporter.public_record(_document("grassroots"))
    second = exporter.public_record(_document("grassroots"))
    assert first is not None and second is not None
    author = first["source"]["author"]
    assert ANON_PATTERN.match(author), author
    assert author == second["source"]["author"], "the handle must be stable across exports"
    assert first["source"]["author_fullname"] == author


def test_no_plaintext_identity_survives_anywhere_in_the_public_record() -> None:
    record = exporter.public_record(_document("grassroots"))
    assert record is not None
    assert NAME not in json.dumps(record, ensure_ascii=False)


def test_public_role_arenas_keep_the_name() -> None:
    for arena in ("parliamentary", "elites"):
        record = exporter.public_record(_document(arena))
        assert record is not None, arena
        assert record["source"]["author"] == NAME, arena


def test_a_mixed_arena_speaker_is_treated_as_private() -> None:
    record = exporter.public_record(_document("elites + grassroots"))
    assert record is not None
    assert ANON_PATTERN.match(record["source"]["author"])


def test_an_unnamed_record_is_not_given_a_handle() -> None:
    document = _document("grassroots")
    document["source"]["author"] = ""
    document["source"]["author_fullname"] = None
    record = exporter.public_record(document)
    assert record is not None
    assert "author" not in record["source"] or record["source"]["author"] == ""
