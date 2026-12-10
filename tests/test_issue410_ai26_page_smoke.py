"""Exercise the actual AI26 entry script after splitting the tab implementations."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from laclaugpt_visualization import ai26_database, config
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.data import normalize_frame

ENTRY = Path(__file__).resolve().parents[1] / "src/laclaugpt_visualization/ai26_dashboard.py"


def test_public_demo_renders_only_approved_tabs(monkeypatch, tmp_path):
    """The real public entry point must work with a fixture and no database."""
    bundle = tmp_path / "records.jsonl"
    record = {
        "schema_version": "1.0.0",
        "project_id": "ai26",
        "source_url": "https://example.test/1",
        "source": {
            "platform": "x",
            "author": "synthetic",
            "arena": "elites",
            "role": "public",
            "public_identity": "public_role_only",
        },
        "content": {"title": "Synthetic record", "text": "AI policy example"},
        "analysis": {"summary": "Example", "formations": ["ai safety"]},
    }
    bundle.write_text(json.dumps(record) + "\n", encoding="utf-8")
    settings = Settings(project_id="ai26", demo_mode=True, demo_bundle=bundle)
    monkeypatch.setattr(config, "get_settings", lambda: settings)

    def refuse_database(*args, **kwargs):
        raise AssertionError("Public demo must not open MongoDB")

    monkeypatch.setattr(ai26_database, "_mongo_client", refuse_database)
    app = AppTest.from_file(str(ENTRY), default_timeout=30).run()
    assert not app.exception
    assert not app.error
    assert [tab.label for tab in app.tabs] == ["Explore", "Networks", "Records"]
    assert app.dataframe
    assert not app.get("download_button")


def test_private_dashboard_renders_nine_tabs_offline(monkeypatch, tmp_path):
    """Render the private tab flow with a synthetic empty snapshot, no services."""
    import pandas as pd

    settings = Settings(
        project_id="ai26",
        storage="distributed",
        storage_backend="mongodb",
        data_backend="mongodb",
        mongodb_uri="mongodb://example.invalid",
        data_dir=tmp_path,
    )
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    snapshot = ai26_database.LiveSnapshot(
        frame=normalize_frame(pd.DataFrame()),
        counts={"records": 0, "analyzed": 0, "processing": 0},
        failures=(),
        loaded_at="2026-01-01T00:00:00+00:00",
        newest_analyzed_at=None,
        analyzed_age_hours=None,
        query_ms=0,
        page_size=500,
    )
    monkeypatch.setattr(ai26_database, "load_ai26_snapshot", lambda *a, **kw: snapshot)
    app = AppTest.from_file(str(ENTRY), default_timeout=30).run()
    assert not app.exception
    assert not app.error
    assert [tab.label for tab in app.tabs] == [
        "Monitor", "Explore", "Networks", "Records", "Reports",
        "RAG Chat", "Configuration", "Hermes", "Diagnostics",
    ]
