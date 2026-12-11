"""Tests for the admin codebooks page helpers (issue #346, increment 3).

The page is a thin rendering shell; we test the pure helpers and the
fail-closed gate, not a live Streamlit session.
"""
from __future__ import annotations

import pytest
import yaml

from laclaugpt_visualization.admin_codebooks import CodebookError
from laclaugpt_visualization.admin_codebooks_page import (
    codebooks_root_for,
    ledger_root_for,
    load_layers,
    open_ledger,
)
from laclaugpt_visualization.config import Settings


def make_settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path, server_host="127.0.0.1", server_port=8501, demo_mode=False, caller="test")


def write_layer(tmp_path, name, entries, version="1"):
    path = tmp_path / "admin" / "codebooks" / f"{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"id": name, "version": version, "entries": entries}), encoding="utf-8")
    return path


class TestCodebooksRoot:
    def test_roots_are_under_data_dir(self, tmp_path):
        settings = make_settings(tmp_path)
        assert codebooks_root_for(settings) == tmp_path / "admin" / "codebooks"
        assert ledger_root_for(settings) == tmp_path / "admin" / "codebooks" / "proposals"

    def test_load_layers_empty_when_root_missing(self, tmp_path):
        assert load_layers(make_settings(tmp_path)) == []

    def test_load_layers_skips_bad_files(self, tmp_path):
        settings = make_settings(tmp_path)
        write_layer(settings.data_dir, "good", {"a": "1"})
        bad = tmp_path / "admin" / "codebooks" / "bad.yaml"
        bad.write_text("id: [unclosed\n", encoding="utf-8")
        layers = load_layers(settings)
        assert [layer.layer_id for layer in layers] == ["good"]

    def test_open_ledger_creates_ledger(self, tmp_path):
        ledger = open_ledger(make_settings(tmp_path))
        assert ledger.list() == []
