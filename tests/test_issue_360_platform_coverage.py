"""Every platform in the store must be able to reach a public copy (#360).

The observation was that `--limit 50` produced a bundle whose manifest said `"platforms": ["rss"]`. The
cause was not a policy: the Mongo query had no sort, so `.limit(n)` returned whatever the store kept
first, and on this corpus that was fifty RSS records. A test cap had quietly turned the study's corpus
into a news reader.

These tests pin two separate things:

* **platform coverage** — a record of any AI26 platform survives export with its allowlisted fields, so no
  platform is excluded by accident of the projection;
* **a cap is a cap** — a bounded export is spread across the platforms present, is deterministic, and says
  in its manifest that it is not the full corpus.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "export_ai26_demo_bundle", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)

PLATFORMS = ("x", "bluesky", "mastodon", "rss", "web", "arxiv", "openalex", "podcast")


def _record(platform: str, n: int) -> dict:
    return {
        "project_id": "ai26",
        "role": "public",
        "public_identity": "public_role_only",
        "source_url": f"https://example.org/{platform}/{n}",
        "source": {"platform": platform, "created_at": "2026-11-01T00:00:00Z", "arena": "elites"},
        "content": {"text": f"a {platform} document"},
        "analysis": {"summary": f"{platform} summary"},
    }


class TestEveryPlatformCanReachAPublicCopy:
    def test_a_record_of_each_platform_survives_export(self) -> None:
        for platform in PLATFORMS:
            row = bundle.public_record(_record(platform, 1), require_text=False)
            assert row is not None, platform
            assert row["source"]["platform"] == platform, platform
            assert row["source_url"].startswith("https://example.org/"), platform
            assert row["content"]["text"] == f"a {platform} document", platform

    def test_nothing_but_allowlisted_fields_travels_with_it(self) -> None:
        row = bundle.public_record(_record("x", 7), require_text=False)
        assert set(row) <= {"schema_version", "project_id", "source_url", "source", "content", "analysis"}
        assert set(row["source"]) <= set(bundle.ALLOWED_SOURCE)


class TestABoundedExportIsStillTheCorpus:
    def test_a_cap_spreads_across_the_platforms_present(self) -> None:
        records = [_record(p, n) for p in PLATFORMS for n in range(20)]
        picked = bundle.balanced_selection(records, 8)
        assert len(picked) == 8
        platforms = {bundle.platform_of(r) for r in picked}
        assert platforms == set(PLATFORMS), platforms

    def test_the_same_store_produces_the_same_sample(self) -> None:
        records = [_record(p, n) for p in PLATFORMS for n in range(5)]
        first = [r["source_url"] for r in bundle.balanced_selection(records, 6)]
        second = [r["source_url"] for r in bundle.balanced_selection(records, 6)]
        assert first == second

    def test_a_single_platform_store_is_taken_as_it_is(self) -> None:
        """Balancing must not fabricate diversity that the store does not have."""
        records = [_record("rss", n) for n in range(10)]
        picked = bundle.balanced_selection(records, 4)
        assert len(picked) == 4
        assert {bundle.platform_of(r) for r in picked} == {"rss"}

    def test_a_limit_larger_than_the_window_returns_everything_once(self) -> None:
        records = [_record(p, 1) for p in PLATFORMS]
        picked = bundle.balanced_selection(records, 100)
        assert len(picked) == len(records)
        assert len({r["source_url"] for r in picked}) == len(records)

    def test_zero_limit_means_no_selection_at_all(self) -> None:
        records = [_record(p, 1) for p in PLATFORMS]
        assert bundle.balanced_selection(records, 0) == records


class TestTheManifestSaysWhichOneItIs:
    def _manifest(self, tmp_path: Path, *, limit: int) -> dict:
        records = [_record(p, 1) for p in PLATFORMS]
        return bundle.write_bundle(
            records, tmp_path, source_label="test", include_empty=True, bounded_limit=limit
        )

    def test_a_capped_bundle_declares_itself_capped(self, tmp_path: Path) -> None:
        manifest = self._manifest(tmp_path, limit=3)
        assert manifest["bounded_limit"] == 3
        assert manifest["is_full_corpus"] is False
        assert "test artifact" in manifest["platform_policy"]

    def test_a_full_bundle_declares_itself_full(self, tmp_path: Path) -> None:
        manifest = self._manifest(tmp_path, limit=0)
        assert manifest["bounded_limit"] is None
        assert manifest["is_full_corpus"] is True

    def test_the_readme_carries_the_policy_so_a_copy_is_not_mysterious(self, tmp_path: Path) -> None:
        self._manifest(tmp_path, limit=2)
        readme = (tmp_path / "README.md").read_text(encoding="utf-8")
        assert "All AI26 platforms present in the store are in scope" in readme
        assert "test artifact" in readme
        assert json.loads((tmp_path / "manifest.json").read_text())["bounded_limit"] == 2
