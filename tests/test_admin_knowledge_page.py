"""Tests for the admin knowledge-base guide page (issue #330, acceptance 1).

We test the pure helpers and the fail-closed gate; no live Streamlit session is
driven here, matching the pattern used for the other admin pages.
"""

from __future__ import annotations

import pytest

from laclaugpt_visualization.admin_knowledge_page import (
    KB_ROOT_ENV,
    guide_path,
    guide_root,
    manifest_path,
    manifest_summary,
    read_guide,
    render_admin_knowledge,
    require_admin,
)
from laclaugpt_visualization.admin_profile import AdminProfileError
from laclaugpt_visualization.config import Settings


def make_settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        server_host="127.0.0.1",
        server_port=8501,
        demo_mode=False,
        caller="test",
    )


class TestAdminGate:
    def test_require_admin_refuses_outside_admin_mode(self, tmp_path, monkeypatch):
        settings = make_settings(tmp_path)
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "")
        with pytest.raises(AdminProfileError):
            require_admin(settings)

    def test_require_admin_refuses_in_demo_mode(self, tmp_path, monkeypatch):
        settings = Settings(
            data_dir=tmp_path,
            server_host="127.0.0.1",
            server_port=8501,
            demo_mode=True,
            caller="test",
        )
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "true")
        with pytest.raises(AdminProfileError):
            require_admin(settings)

    def test_renderer_fails_closed_without_admin_mode(self, tmp_path, monkeypatch):
        settings = make_settings(tmp_path)
        monkeypatch.setenv("LACLAUGPT_VIS_ADMIN_MODE", "")
        # The renderer must never reach the guide read when the gate is closed.
        monkeypatch.setenv(KB_ROOT_ENV, str(tmp_path / "missing-root"))
        render_admin_knowledge(settings)  # returns after st.error; must not raise


class TestGuideResolution:
    def test_unset_root_is_none(self, monkeypatch):
        monkeypatch.delenv(KB_ROOT_ENV, raising=False)
        assert guide_root({}) is None

    def test_root_comes_from_environment(self, tmp_path):
        assert guide_root({KB_ROOT_ENV: str(tmp_path)}) == tmp_path

    def test_blank_root_is_none(self):
        assert guide_root({KB_ROOT_ENV: "   "}) is None

    def test_paths_are_relative_to_the_root(self, tmp_path):
        assert guide_path(tmp_path) == tmp_path / "knowledge_base" / "README.md"
        assert manifest_path(tmp_path) == tmp_path / "knowledge_base" / "files.sha256"


class TestReadGuide:
    def test_reads_utf8_text(self, tmp_path):
        kb = tmp_path / "knowledge_base"
        kb.mkdir()
        (kb / "README.md").write_text("# Guide\n\nWhat researchers can change.\n", encoding="utf-8")
        text, message = read_guide(guide_path(tmp_path))
        assert text is not None and "What researchers can change" in text
        assert message == ""

    def test_missing_guide_explains_configuration(self, tmp_path):
        text, message = read_guide(guide_path(tmp_path))
        assert text is None
        assert KB_ROOT_ENV in message

    def test_unreadable_guide_does_not_raise(self, tmp_path):
        target = tmp_path / "knowledge_base" / "README.md"
        target.parent.mkdir()
        target.mkdir()  # a directory where a file is expected
        text, message = read_guide(target)
        assert text is None
        assert message


class TestManifestSummary:
    def test_counts_entries_and_ignores_blanks_and_comments(self, tmp_path):
        kb = tmp_path / "knowledge_base"
        kb.mkdir()
        lines = [
            "# header",
            "a" * 64 + "  one.md",
            "",
            "b" * 64 + "  two.md",
        ]
        (kb / "files.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
        summary = manifest_summary(manifest_path(tmp_path))
        assert summary == {"present": True, "entries": 2}

    def test_missing_manifest_is_reported_not_raised(self, tmp_path):
        assert manifest_summary(manifest_path(tmp_path)) == {"present": False, "entries": 0}
