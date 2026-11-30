import pytest

from scripts.export_ai26_demo_bundle import (
    _mongo_target_from_env,
    _synthetic,
    audit_public_record,
    public_record,
    validate_export_scope,
    write_bundle,
)


def test_matching_aliases(monkeypatch):
    for prefix in ("LACLAUGPT_MONGODB", "LACLAUGPT_VIS_MONGODB"):
        monkeypatch.setenv(prefix + "_URI", "mongodb://example.invalid")
        monkeypatch.setenv(prefix + "_DATABASE", "ai26")
    assert _mongo_target_from_env() == ("mongodb://example.invalid", "ai26")


def test_scope_requires_explicit_target(monkeypatch):
    for key in ("AI26_EXPORT_PROJECT", "AI26_EXPORT_DATABASE", "AI26_EXPORT_COLLECTIONS"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises((ValueError, TypeError)):
        validate_export_scope("ai26")
    monkeypatch.setenv("AI26_EXPORT_PROJECT", "ai26")
    monkeypatch.setenv("AI26_EXPORT_DATABASE", "ai26")
    monkeypatch.setenv("AI26_EXPORT_COLLECTIONS", "ai26__records,ai26__analysis_results")
    validate_export_scope("ai26")
    with pytest.raises((ValueError, TypeError)):
        validate_export_scope("other")


@pytest.mark.parametrize("scope", ["ep24", "", None])
def test_mixed_project_rejected_before_writing(tmp_path, scope):
    rows = _synthetic()
    rows[-1]["project_id"] = scope
    with pytest.raises(ValueError, match="scope"):
        write_bundle(rows, tmp_path / "export")
    assert not (tmp_path / "export").exists()


@pytest.mark.parametrize("field", ["review_status", "evidence_ids", "provenance_id"])
def test_nested_private_key_rejected(field):
    row = public_record(_synthetic()[0])
    row["analysis"]["affects"] = [{"label": [{field: "private"}]}]
    with pytest.raises((ValueError, TypeError)):
        audit_public_record(row)


def test_nested_content_rejected():
    row = public_record(_synthetic()[0])
    row["content"]["text"] = {"review_status": "private"}
    with pytest.raises((ValueError, TypeError)):
        audit_public_record(row)


def test_received_snapshot_rejects_resigned_private_payload(tmp_path):
    import hashlib
    import json
    import subprocess
    import sys

    write_bundle(_synthetic(), tmp_path)
    manifest_file = tmp_path / "manifest.json"
    trusted = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
    cmd = [sys.executable, "scripts/verify_ai26_demo_snapshot.py", str(tmp_path),
           "--manifest-sha256", trusted]
    assert subprocess.run(cmd, check=False).returncode == 0
    records = tmp_path / "records.jsonl"
    rows = [json.loads(line) for line in records.read_text().splitlines()]
    rows[-1]["analysis"]["affects"] = [{"label": {"review_status": "private"}}]
    records.write_text("".join(json.dumps(row) + "\n" for row in rows))
    manifest = json.loads(manifest_file.read_text())
    manifest["files"]["records.jsonl"] = hashlib.sha256(records.read_bytes()).hexdigest()
    manifest_file.write_text(json.dumps(manifest))
    assert subprocess.run(cmd, check=False).returncode != 0
    cmd[-1] = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
    assert subprocess.run(cmd, check=False).returncode != 0


def test_archive_metadata_never_exported(tmp_path):
    import json

    from scripts.export_ai26_demo_bundle import audit_public_payload

    rows = _synthetic()
    marker = "private-archive-sentinel"
    archive = {"attachment_id": marker, "object_ref": "s3://private/" + marker,
               "analysis_state": "deferred"}
    rows[0].setdefault("source", {}).setdefault("raw_metadata", {})[
        "ai26_attachment_archive"] = {"hash": archive}
    rows[0].setdefault("content", {})["file_references"] = [archive]
    rows[0]["content"]["media_references"] = [archive]
    write_bundle(rows, tmp_path)
    for path in tmp_path.rglob("*.json*"):
        assert marker not in path.read_text()
    for graph in (False, True):
        with pytest.raises(ValueError, match="forbidden public field"):
            audit_public_payload({"nested": {"ai26_attachment_archive": archive}}, graph=graph)
    assert marker not in json.dumps(public_record(rows[0]))
