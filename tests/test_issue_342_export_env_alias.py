"""The demo export must accept the dashboard's own database variable names (#342).

The handover runbook tells an operator to export the bundle with the same environment the
dashboard uses. It could not: the dashboard reads ``LACLAUGPT_VIS_MONGODB_URI``/``_DATABASE``
(issue #330) while the exporter read ``LACLAUGPT_MONGODB_URI``/``_DATABASE``, and it refused to
start until the operator translated the two by hand. That translation is exactly the step where a
bundle gets built from the wrong store — the failure would be silent, because every file in the
bundle would still be internally consistent.

These tests pin both families and fail-closed rejection of conflicting or partial settings.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "export_ai26_demo_bundle", ROOT / "scripts" / "export_ai26_demo_bundle.py"
)
assert _spec and _spec.loader
bundle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bundle)

_VARIABLES = (
    "LACLAUGPT_MONGODB_URI",
    "LACLAUGPT_MONGODB_DATABASE",
    "LACLAUGPT_VIS_MONGODB_URI",
    "LACLAUGPT_VIS_MONGODB_DATABASE",
)


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch):
    for name in _VARIABLES:
        monkeypatch.delenv(name, raising=False)


def test_the_dashboard_variables_are_enough(monkeypatch):
    """A copy configured exactly as the runbook says can export without renaming anything."""
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://demo-host:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "ai26")

    assert bundle._mongo_target_from_env() == ("mongodb://demo-host:27017", "ai26")


def test_the_exporter_variables_still_work(monkeypatch):
    """Existing export commands keep working unchanged."""
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://legacy-host:27017")
    monkeypatch.setenv("LACLAUGPT_MONGODB_DATABASE", "vasama_ai")

    assert bundle._mongo_target_from_env() == ("mongodb://legacy-host:27017", "vasama_ai")


def test_conflicting_database_families_fail_closed_without_exposing_values(monkeypatch):
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://chosen:27017")
    monkeypatch.setenv("LACLAUGPT_MONGODB_DATABASE", "chosen_db")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://dashboard:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "dashboard_db")

    with pytest.raises(ValueError, match="conflicting") as error:
        bundle._mongo_target_from_env()
    assert "chosen" not in str(error.value)
    assert "dashboard_db" not in str(error.value)


def test_matching_database_families_are_accepted(monkeypatch):
    for prefix in ("LACLAUGPT", "LACLAUGPT_VIS"):
        monkeypatch.setenv(f"{prefix}_MONGODB_URI", "mongodb://same:27017")
        monkeypatch.setenv(f"{prefix}_MONGODB_DATABASE", "ai26")
    assert bundle._mongo_target_from_env() == ("mongodb://same:27017", "ai26")


def test_a_half_configured_environment_is_refused(monkeypatch):
    """A URI without a database, or the reverse, must fail rather than guess a default."""
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_URI", "mongodb://demo-host:27017")
    with pytest.raises(ValueError, match="incomplete"):
        bundle._mongo_target_from_env()

    monkeypatch.delenv("LACLAUGPT_VIS_MONGODB_URI")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "ai26")
    with pytest.raises(ValueError, match="incomplete"):
        bundle._mongo_target_from_env()


def test_no_environment_is_refused():
    assert bundle._mongo_target_from_env() is None


def test_two_partial_families_cannot_be_combined(monkeypatch):
    monkeypatch.setenv("LACLAUGPT_MONGODB_URI", "mongodb://store-a:27017")
    monkeypatch.setenv("LACLAUGPT_VIS_MONGODB_DATABASE", "ai26")
    with pytest.raises(ValueError, match="incomplete"):
        bundle._mongo_target_from_env()
