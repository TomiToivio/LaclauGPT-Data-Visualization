"""Public exports of contribution-level arena metadata, using synthetic data only.

A2 (#448, owner decision 2026-12-13): the public demo is the public-role-only
artefact. The exporter declares role=public / public_identity=public_role_only
at export time for arena-carrying records; ordinary arenas (grassroots, mixed)
are published anonymised and with a de-identified source URL. Input role
declarations are not required and no longer gate publication.
"""
import unittest

from scripts.export_ai26_demo_bundle import audit_public_record, public_record


class ArenaPublication(unittest.TestCase):
    def record(self, **fields):
        base = {"project_id": "ai26", "source_url": "https://example.invalid/fixture",
                    "source": {"platform": "web"}, "content": {"text": "searchable quotation"}}
        # ``source`` may be overridden wholesale by a test.
        if "source" in fields:
            src = fields.pop("source")
            base["source"] = src
        base.update(fields)
        return base

    def test_public_organization_overlap(self):
        # Declarations may still be present; a mixed grassroots+elites record is
        # published (as ordinary: anonymised) and the row is idempotent.
        record = self.record(role="public", public_identity="public_role_only",
                             arenas=["grassroots", "elites"], relevance="relevant")
        row = public_record(record)
        self.assertEqual(row["source"]["arena"], "grassroots + elites")
        self.assertEqual(row["source"]["role"], "public")
        self.assertEqual(row["source"]["public_identity"], "public_role_only")
        audit_public_record(row)
        self.assertEqual(public_record(row), row)

    def test_arena_publishes_without_input_declaration(self):
        # The reason A2 exists: production records carry an arena but never a
        # role/public_identity declaration. Elites are named.
        row = public_record(self.record(arena="elites"))
        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row["source"]["role"], "public")
        self.assertEqual(row["source"]["public_identity"], "public_role_only")
        self.assertEqual(row["source_url"], "https://example.invalid/fixture")

    def test_grassroots_published_anonymised_and_deidentified(self):
        # A2: a grassroots record needs NO relevance declaration — it is
        # published anonymised and its source URL de-identified.
        row = public_record(self.record(
            arena="grassroots",
            source={"platform": "mastodon", "author": "Handle123"}))
        self.assertIsNotNone(row)
        assert row is not None
        self.assertTrue(row["source"]["author"].startswith("anon:"))
        self.assertTrue(row["source_url"].startswith("anon:"))

    def test_arenaless_off_topic_and_unassigned(self):
        # No/unknown arena, media, or a declared not-relevant record still drop.
        for arena, relevance in [
            ("unknown", "relevant"), (None, "relevant"),
            ("grassroots", "irrelevant"), ("grassroots", "unknown"),
            ("media", "relevant"),
        ]:
            with self.subTest(arena=arena, relevance=relevance):
                fields = {"arena": arena} if arena else {}
                if relevance:
                    fields["relevance"] = relevance
                self.assertIsNone(public_record(self.record(**fields), require_text=False))

    def test_withheld_privacy_still_drops(self):
        doc = self.record(arena="elites")
        doc["privacy"] = {"identity": "withheld"}
        self.assertIsNone(public_record(doc))

    def test_scope_check(self):
        doc = self.record(arena="grassroots")
        doc["project_id"] = "ep24"
        with self.assertRaises(ValueError):
            public_record(doc)