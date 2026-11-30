import unittest

from pydantic import SecretStr, ValidationError

from laclaugpt_visualization.research_assistant import (
    Job, Query, ResearchClient, Result, ServiceUnavailable,
    enabled, job_message, principal_id, status_message,
)

CID = "a" * 32


class ResearchAssistantTests(unittest.TestCase):
    def test_private_gate(self):
        self.assertTrue(enabled(demo_mode=False, project_id="ai26", authenticated=True,
                                opted_in=True))
        for demo, project, auth, opt in [(True, "ai26", True, True),
                                         (False, "ep24", True, True),
                                         (False, "ai26", False, True),
                                         (False, "ai26", True, False)]:
            self.assertFalse(enabled(demo_mode=demo, project_id=project,
                                     authenticated=auth, opted_in=opt))

    def test_scope_and_principal(self):
        with self.assertRaises(ValidationError):
            Query(project_id="ep24", query="question", conversation_id=CID)
        with self.assertRaises(PermissionError):
            principal_id("", "subject")
        self.assertNotEqual(principal_id("issuer", "one"), principal_id("issuer", "two"))

    def test_endpoint(self):
        for endpoint in ("http://example.invalid", "https://user:pass@example.invalid",
                         "https://example.invalid/?token=x"):
            with self.assertRaises(ValueError):
                ResearchClient(endpoint, SecretStr("synthetic"), "principal")

    def test_matching_response_and_status(self):
        query = Query(query="question", conversation_id=CID)
        client = ResearchClient("https://example.invalid", SecretStr("synthetic"), "principal")
        result = Result(project_id="ai26", contract_version="ai26-research-v1",
                        request_id=query.request_id, conversation_id=CID,
                        status="insufficient_evidence", jobs=[
                            Job(task_id="t1", operation="collection.discover", status="deferred")
                        ])
        calls = []
        def call(path, payload):
            calls.append((path, payload))
            return result.model_dump(mode="json")
        client._call = call
        self.assertEqual(client.submit(query), result)
        self.assertEqual(client.status(query), result)
        self.assertNotIn("query", calls[-1][1])
        self.assertIn("Insufficient", status_message(result))
        self.assertIn("awaiting", job_message(result.jobs[0]))
        client._call = lambda *_: result.model_copy(update={"conversation_id": "b"*32}).model_dump()
        with self.assertRaises(ServiceUnavailable):
            client.submit(query)


if __name__ == "__main__":
    unittest.main()
