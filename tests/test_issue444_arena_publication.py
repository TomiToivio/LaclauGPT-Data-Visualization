"""Public exports of contribution-level arena metadata, using synthetic data only."""
import unittest

from scripts.export_ai26_demo_bundle import audit_public_record, public_record


class ArenaPublication(unittest.TestCase):
    def record(self, **fields):
        return dict(project_id="ai26", source_url="https://example.invalid/fixture",
                    source={"platform": "web"}, content={"text": "searchable quotation"},
                    **fields)

    def test_public_organization_overlap(self):
        record = self.record(role="public", public_identity="public_role_only",
                             arenas=["grassroots", "elites"], relevance="relevant")
        row = public_record(record)
        self.assertEqual(row["source"]["arena"], "grassroots + elites")
        audit_public_record(row)
        self.assertEqual(public_record(row), row)

    def test_ordinary_unknown_off_topic_and_unassigned(self):
        for role, arena, relevance in [
            ("ordinary", "grassroots", "relevant"), ("unknown", "parliamentary", "relevant"),
            ("public", "grassroots", "irrelevant"), ("public", "unknown", "relevant"),
            ("public", "grassroots", "unknown"),
        ]:
            with self.subTest(role=role, arena=arena, relevance=relevance):
                self.assertIsNone(public_record(self.record(role=role, arena=arena,
                    public_identity="public_role_only", relevance=relevance), require_text=False))
        self.assertIsNone(public_record(self.record(arena="elites")))

    def test_conflicting_role_and_foreign_scope(self):
        doc = self.record(role="ordinary", arena="grassroots")
        doc["result"] = self.record(role="public", public_identity="public_role_only",
                                    arena="parliamentary")
        self.assertIsNone(public_record(doc))
        doc["project_id"] = "ep24"
        with self.assertRaises(ValueError):
            public_record(doc)
