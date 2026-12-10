"""Which platforms a public bundle carries is a decision, not an accident (#360).

The exporter used to take whatever the store returned. On this corpus that includes records whose platform
could not be identified at capture, so a "public demo" widened its own approved scope simply by being built.
These tests pin the scope: named platforms, an explicit way to ask for a wider one, and a manifest that says
which scope produced the bundle.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "export_ai26_demo_bundle", REPO / "scripts" / "export_ai26_demo_bundle.py"
)
assert SPEC and SPEC.loader
exporter = importlib.util.module_from_spec(SPEC)
sys.modules["export_ai26_demo_bundle"] = exporter
SPEC.loader.exec_module(exporter)


def record(
    platform: str | None, *, text: str = "synthetic text", url: str = "https://example.invalid/1"
) -> dict:
    source = {"created_at": "2026-11-30T04:00:00Z", "author": "example", "arena": "elites"}
    if platform is not None:
        source["platform"] = platform
    return {
        "schema_version": "1.2.0",
        "project_id": "ai26",
        # Issue #444: a public row must declare its role and identity policy. A synthetic record
        # declares them here; the exporter may not infer permission from a platform or an arena.
        "role": "public",
        "public_identity": "public_role_only",
        "source_url": url,
        "source": source,
        "content": {"text": text, "language": "en"},
        "raw_capture": {"payload": {"html": "private raw"}},
        "provenance": [{"metadata": {"machine": "laptop"}}],
        "analysis": {"summary": "public summary", "internal_notes": "private"},
    }


def bundle(tmp_path: Path, rows: list[dict], *, platforms=None) -> dict:
    return exporter.write_bundle(
        rows,
        tmp_path / "bundle",
        as_of="2026-11-30T00:00:00Z",
        source_label="test",
        platforms=platforms,
    )


def emitted(tmp_path: Path) -> list[dict]:
    lines = (tmp_path / "bundle" / "records.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestScope:
    def test_by_default_an_identified_platform_is_carried_and_an_unknown_one_is_not(self, tmp_path):
        manifest = bundle(
            tmp_path,
            [
                record("x", url="https://example.invalid/x"),
                record(None, url="https://example.invalid/u"),
            ],
            platforms=exporter.BUNDLE_PLATFORM_DEFAULT,
        )

        assert manifest["platforms"] == ["x"]
        assert [row["source_url"] for row in emitted(tmp_path)] == ["https://example.invalid/x"]
        assert manifest["dropped_records"] == 1

    def test_naming_the_platform_carries_it_and_nothing_else(self, tmp_path):
        manifest = bundle(
            tmp_path,
            [
                record("x", url="https://example.invalid/x"),
                record("rss", url="https://example.invalid/r"),
            ],
            platforms=("rss",),
        )

        assert manifest["platforms"] == ["rss"]
        assert [row["source_url"] for row in emitted(tmp_path)] == ["https://example.invalid/r"]

    def test_unknown_can_be_requested_explicitly_and_then_is_named_in_the_manifest(self, tmp_path):
        manifest = bundle(tmp_path, [record(None)], platforms=("unknown",))

        # Publishing a record whose platform was never identified is a decision, so it must be requested by
        # name — and the bundle must say that is what it contains.
        assert manifest["platforms"] == ["unknown"]
        assert manifest["platforms_requested"] == ["unknown"]

    def test_the_manifest_records_the_scope_that_produced_the_bundle(self, tmp_path):
        manifest = bundle(tmp_path, [record("x")], platforms=("x", "bluesky"))

        assert manifest["platforms_requested"] == ["bluesky", "x"]
        readme = (tmp_path / "bundle" / "README.md").read_text(encoding="utf-8")
        assert "bluesky, x" in readme


class TestProjection:
    def test_a_social_record_survives_with_allowlisted_fields_only(self, tmp_path):
        bundle(tmp_path, [record("x")])
        row = emitted(tmp_path)[0]

        assert row["source"]["platform"] == "x"
        assert row["content"]["text"] == "synthetic text"
        assert "raw_capture" not in row
        assert "provenance" not in row
        assert "internal_notes" not in row["analysis"]
        assert row["analysis"]["summary"] == "public summary"

    def test_no_platform_named_at_all_keeps_every_identified_record(self, tmp_path):
        manifest = bundle(
            tmp_path,
            [
                record("x", url="https://example.invalid/x"),
                record("rss", url="https://example.invalid/r"),
            ],
            platforms=None,
        )

        assert manifest["platforms"] == ["rss", "x"]
        assert manifest["platforms_requested"] == "all declared"


def test_default_scope_keeps_all_known_ai26_platforms(tmp_path):
    known = ("arxiv", "bluesky", "mastodon", "openalex", "podcast", "reddit", "rss", "web", "x", "youtube")
    rows = [record(platform, url=f"https://example.invalid/{platform}") for platform in known]
    rows.append(record(None, url="https://example.invalid/unknown"))
    manifest = bundle(tmp_path, rows, platforms=exporter.BUNDLE_PLATFORM_DEFAULT)
    assert manifest["platforms"] == sorted(known)
    assert manifest["dropped_records"] == 1


def test_synthetic_cli_respects_an_explicit_scope(tmp_path):
    assert exporter.main(["--synthetic", "--platforms", "rss", "--output", str(tmp_path / "bundle")]) == 0
    assert all(row["source"]["platform"] == "rss" for row in emitted(tmp_path))
