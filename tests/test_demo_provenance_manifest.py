"""A demo page must be able to say which export it is showing (#97).

On laclaugpt.site the public page rendered ``data as of not recorded`` while the bundle it had loaded
carried a perfectly good ``data_as_of`` in its manifest: the page was repeating an operator
environment variable that nobody had set. The bundle's own manifest is the authority, and a bundle
that cannot say when its data was collected, or that is a bounded or synthetic test artifact, has to
say so on the page instead of passing for current research.
"""

from __future__ import annotations

import json

from laclaugpt_visualization.demo_provenance import (
    provenance_line,
    provenance_warnings,
    read_bundle_provenance,
    records_file,
)

AS_OF = "2026-12-01T23:52:11.158000+00:00"
GENERATED = "2026-12-02T00:27:49.728316+00:00"
COMMIT = "b110b76b17cf1c5c1a49a448240be45432f7ac92"


def write_bundle(tmp_path, **manifest):
    bundle = tmp_path / "ai26-20261202"
    bundle.mkdir(exist_ok=True)
    (bundle / "records.jsonl").write_text("{}\n{}\n", encoding="utf-8")
    if manifest is not None:
        (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return bundle


def full_manifest(**overrides):
    payload = {
        "bundle_version": 1,
        "records": 23100,
        "data_as_of": AS_OF,
        "generated_at": GENERATED,
        "code_revision": COMMIT,
        "dropped_records": 0,
        "is_full_corpus": True,
        "platforms": ["mastodon", "x"],
        "platforms_requested": ["mastodon", "x"],
    }
    payload.update(overrides)
    return payload


def test_the_page_reports_the_manifest_date_not_an_operator_variable(tmp_path):
    provenance = read_bundle_provenance(write_bundle(tmp_path, **full_manifest()))

    line = provenance_line(provenance)

    assert "data as of 2026-12-01T23:52Z" in line
    assert "bundle ai26-20261202" in line
    assert "exported from b110b76b17cf" in line
    assert provenance_warnings(provenance) == []


def test_a_bundle_without_a_manifest_says_so_instead_of_raising(tmp_path):
    bundle = write_bundle(tmp_path, **full_manifest())
    (bundle / "manifest.json").unlink()

    provenance = read_bundle_provenance(bundle)

    assert provenance.manifest_present is False
    assert provenance.manifest_error == "missing"
    assert "data as of not recorded" in provenance_line(provenance)
    assert any("cannot be checked" in message for message in provenance_warnings(provenance))


def test_an_unreadable_manifest_is_reported_not_fatal(tmp_path):
    bundle = write_bundle(tmp_path, **full_manifest())
    (bundle / "manifest.json").write_text("{not json", encoding="utf-8")

    provenance = read_bundle_provenance(bundle)

    assert provenance.manifest_present is False
    warnings = provenance_warnings(provenance)
    assert any("JSONDecodeError" in message for message in warnings)


def test_a_synthetic_bundle_is_named_a_test_artifact(tmp_path):
    provenance = read_bundle_provenance(
        write_bundle(tmp_path, **full_manifest(data_as_of="synthetic"))
    )

    assert provenance.is_test_artifact is True
    assert any("test artifact" in message for message in provenance_warnings(provenance))


def test_a_bounded_bundle_is_named_a_test_artifact(tmp_path):
    provenance = read_bundle_provenance(
        write_bundle(tmp_path, **full_manifest(is_full_corpus=False, bounded_limit=500))
    )

    assert provenance.is_test_artifact is True


def test_a_platform_the_export_did_not_deliver_is_a_warning(tmp_path):
    provenance = read_bundle_provenance(
        write_bundle(
            tmp_path,
            **full_manifest(
                platforms=["mastodon"],
                platforms_requested=["mastodon", "reddit", "youtube"],
            ),
        )
    )

    assert provenance.missing_platforms == ("reddit", "youtube")
    assert any("missing reddit, youtube" in message for message in provenance_warnings(provenance))


def test_a_manifest_that_disagrees_with_the_loaded_file_is_a_warning(tmp_path):
    provenance = read_bundle_provenance(write_bundle(tmp_path, **full_manifest()))

    warnings = provenance_warnings(provenance, loaded=2)

    assert any("the file and the manifest disagree" in message for message in warnings)


def test_an_operator_declared_date_that_contradicts_the_bundle_is_a_warning(tmp_path):
    provenance = read_bundle_provenance(write_bundle(tmp_path, **full_manifest()))

    warnings = provenance_warnings(provenance, declared_as_of="2026-01-01T00:00:00Z")

    assert any("The bundle is the authority" in message for message in warnings)


def test_dropped_records_are_disclosed(tmp_path):
    provenance = read_bundle_provenance(write_bundle(tmp_path, **full_manifest(dropped_records=340)))

    assert any("340 records were dropped" in message for message in provenance_warnings(provenance))


def test_the_configured_path_may_be_the_bundle_or_the_records_file(tmp_path):
    bundle = write_bundle(tmp_path, **full_manifest())

    assert records_file(bundle, tmp_path / "default") == bundle / "records.jsonl"
    assert records_file(bundle / "records.jsonl", tmp_path / "default") == bundle / "records.jsonl"
    assert records_file(None, tmp_path / "default") == tmp_path / "default" / "records.jsonl"


def test_an_empty_bundle_name_falls_back_to_the_directory_name(tmp_path):
    bundle = write_bundle(tmp_path, **full_manifest())

    provenance = read_bundle_provenance(bundle / "records.jsonl")

    assert provenance.name == "ai26-20261202"
    assert provenance.records == 23100


def test_a_manifest_value_that_is_not_a_timestamp_is_not_rendered(tmp_path):
    """The as-of string reaches the page; anything that is not an ISO stamp must not."""
    bundle = write_bundle(tmp_path, **full_manifest(data_as_of="<script>alert(1)</script>"))

    provenance = read_bundle_provenance(bundle)
    line = provenance_line(provenance)

    assert "<script>" not in line
    assert "data as of not recorded" in line

