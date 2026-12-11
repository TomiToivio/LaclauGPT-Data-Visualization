"""The demo's advertised ``data_as_of`` must never be a moment that has not happened (#439).

``write_bundle`` chooses the label from the newest surviving ``source.created_at``, with a deliberate
one-day grace window so clock skew and slightly-ahead publication dates do not empty the sample. The
same ``max()`` value was then published as ``data_as_of``, so a record stamped ahead of the export
made the manifest advertise data "as of" a future instant: the only freshness signal the public page
has, and indistinguishable from a stale bundle. Measured on ``ai26-20261209`` the label was
``2026-12-09T08:00:00Z`` against ``generated_at 2026-12-09T00:42:14Z``.

The fix clamps the label to ``now`` and records that the clamp happened. The grace window itself is
untouched: ahead-dated records still count as records, they just cannot move the as-of label.
"""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "export_ai26_demo_bundle", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)

NOW = datetime.now(UTC)


def _record(created_at: str, url: str) -> dict:
    return {
        "project_id": "ai26",
        "role": "public",
        "public_identity": "public_role_only",
        "relevance": "relevant",
        "source_url": url,
        "source": {"platform": "web", "arena": "elites", "created_at": created_at},
        "content": {"text": "synthetic quotation"},
    }


def _export(tmp_path: Path, records: list[dict], **kwargs) -> dict:
    bundle.write_bundle(records, tmp_path, **kwargs)
    return json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()


def test_a_future_dated_record_cannot_advance_the_as_of_label(tmp_path):
    manifest = _export(
        tmp_path,
        [_record(_iso(NOW - timedelta(hours=2)), "https://example.org/past"),
         _record(_iso(NOW + timedelta(hours=5)), "https://example.org/ahead")],
    )

    label = datetime.fromisoformat(manifest["data_as_of"])

    assert label <= datetime.now(UTC)
    assert manifest["data_as_of_clamped"] is True
    # The ahead-dated record still exists in the bundle; only the label is clamped.
    assert manifest["records"] == 2


def test_a_past_only_bundle_names_its_newest_record_and_is_not_clamped(tmp_path):
    newest = NOW - timedelta(minutes=30)
    manifest = _export(
        tmp_path,
        [_record(_iso(NOW - timedelta(days=3)), "https://example.org/older"),
         _record(_iso(newest), "https://example.org/newest")],
    )

    assert abs((datetime.fromisoformat(manifest["data_as_of"]) - newest).total_seconds()) < 1
    assert manifest["data_as_of_clamped"] is False


def test_an_explicit_operator_as_of_is_never_clamped(tmp_path):
    manifest = _export(
        tmp_path,
        [_record(_iso(NOW + timedelta(hours=1)), "https://example.org/ahead")],
        as_of="synthetic",
    )

    assert manifest["data_as_of"] == "synthetic"
    assert manifest["data_as_of_clamped"] is False
