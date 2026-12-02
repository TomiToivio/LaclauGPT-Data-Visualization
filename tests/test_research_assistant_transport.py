"""Transport-level contract tests for the Research Assistant client (#384).

`tests/test_research_assistant.py` covers the private gate, the typed query/result models and the
identity check. It stubs `_call`, so everything the client actually does on the wire — the request
it builds, the credentials it attaches, and how it fails — is untested. Those are the properties
that decide whether a compromised or misconfigured upstream can leak private material into the UI:

* the bearer token and the delegated principal are sent as headers and never in the body;
* an upstream error body, a wrong content type, an oversized response and a redirect all collapse
  into one opaque `ServiceUnavailable`, because the exception text is rendered to a user;
* a response carrying fields the contract does not define fails closed rather than being accepted
  with whatever the server added;
* a retry keeps the caller's `request_id` and `conversation_id`, so the server can deduplicate.

Synthetic only: a stub opener, no network, no credentials beyond the literal "synthetic".
"""
from __future__ import annotations

import io
import json
import unittest
from urllib.error import HTTPError, URLError

from pydantic import SecretStr

from laclaugpt_visualization.research_assistant import (
    MAX_RESPONSE,
    NoRedirect,
    Query,
    RequestReference,
    ResearchClient,
    Result,
    ServiceUnavailable,
)

CID = "a" * 32
RID = "b" * 32


def _client() -> ResearchClient:
    return ResearchClient(
        "https://research.example.invalid", SecretStr("synthetic-token"), "principal-sha256"
    )


class _Response(io.BytesIO):
    """Minimal stand-in for the object `urllib` returns from `opener.open`."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _Opener:
    """Records requests and answers with a canned body or raises a canned exception."""

    def __init__(self, body: bytes | str = b"{}", error: BaseException | None = None):
        self.body = body.encode() if isinstance(body, str) else body
        self.error = error
        self.requests: list = []
        self.timeouts: list[float] = []

    def open(self, request, timeout=None):
        self.requests.append(request)
        self.timeouts.append(timeout)
        if self.error is not None:
            raise self.error
        return _Response(self.body)


def _result_body(query: Query, **overrides) -> str:
    payload = {
        "project_id": "ai26",
        "contract_version": "ai26-research-v1",
        "conversation_id": query.conversation_id,
        "request_id": query.request_id,
        "status": "answered",
        "answer": "Synthetic answer.",
        "evidence": [
            {
                "record_id": "rec-1",
                "source_url": "https://example.org/a",
                "excerpt": "Synthetic excerpt.",
                "kind": "participant",
            }
        ],
    }
    payload.update(overrides)
    return json.dumps(payload)


class _QueryCase(unittest.TestCase):
    def setUp(self):
        self.query = Query(query="Mitä tekoälystä sanotaan?", conversation_id=CID, request_id=RID)
        self.client = _client()


class RequestShapeTests(_QueryCase):
    def test_reconnect_from_new_client_without_original_question(self):
        client = _client()
        client.opener = _Opener(_result_body(self.query))
        reference = RequestReference(conversation_id=CID, request_id=RID)
        result = client.status(reference)
        self.assertEqual(result.evidence[0].record_id, "rec-1")
        request, = client.opener.requests
        self.assertTrue(request.full_url.endswith("/v1/research/status"))
        self.assertEqual(json.loads(request.data), reference.model_dump())

    def test_query_is_posted_as_json_to_the_documented_route(self):
        opener = _Opener(_result_body(self.query))
        self.client.opener = opener

        self.client.submit(self.query)

        request = opener.requests[0]
        self.assertEqual(request.full_url, "https://research.example.invalid/v1/research/query")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        sent = json.loads(request.data)
        self.assertEqual(sent["project_id"], "ai26")
        self.assertEqual(sent["contract_version"], "ai26-research-v1")
        self.assertEqual(sent["request_id"], RID)
        self.assertEqual(sent["conversation_id"], CID)

    def test_credentials_travel_in_headers_and_never_in_the_body(self):
        opener = _Opener(_result_body(self.query))
        self.client.opener = opener

        self.client.submit(self.query)

        request = opener.requests[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer synthetic-token")
        self.assertEqual(request.get_header("X-ai26-principal"), "principal-sha256")
        self.assertNotIn("synthetic-token", request.data.decode())
        self.assertNotIn("principal-sha256", request.data.decode())

    def test_status_sends_only_the_four_identity_fields(self):
        opener = _Opener(_result_body(self.query))
        self.client.opener = opener

        self.client.status(self.query)

        sent = json.loads(opener.requests[0].data)
        self.assertEqual(
            set(sent), {"project_id", "contract_version", "conversation_id", "request_id"}
        )

    def test_the_timeout_is_bounded_and_passed_to_the_transport(self):
        opener = _Opener(_result_body(self.query))
        self.client.opener = opener

        self.client.submit(self.query)

        self.assertEqual(opener.timeouts, [self.client.timeout])
        with self.assertRaises(ValueError):
            ResearchClient("https://example.invalid", SecretStr("t"), "p", timeout=30)

    def test_a_retry_reuses_the_callers_request_id(self):
        """The server deduplicates by request_id, so a retry must not mint a new one."""
        opener = _Opener(_result_body(self.query))
        self.client.opener = opener

        self.client.submit(self.query)
        self.client.submit(self.query)

        self.assertEqual([json.loads(r.data)["request_id"] for r in opener.requests], [RID, RID])


class FailureModeTests(_QueryCase):
    def test_an_upstream_error_body_never_reaches_the_caller(self):
        error = HTTPError(
            "https://research.example.invalid/v1/research/query",
            403,
            "Forbidden",
            {},
            io.BytesIO(b'{"detail": "principal-sha256 denied; token=synthetic-token"}'),
        )
        self.client.opener = _Opener(error=error)

        with self.assertRaises(ServiceUnavailable) as raised:
            self.client.submit(self.query)

        message = str(raised.exception)
        for secret in ("principal-sha256", "synthetic-token", "denied", "research.example.invalid"):
            self.assertNotIn(secret, message)

    def test_transport_failures_collapse_into_one_opaque_error(self):
        for error in (URLError("connection refused to 10.0.0.1"), TimeoutError("timed out"), OSError("socket")):
            self.client.opener = _Opener(error=error)
            with self.assertRaises(ServiceUnavailable) as raised:
                self.client.submit(self.query)
            self.assertIn("unavailable", str(raised.exception))
            self.assertNotIn("10.0.0.1", str(raised.exception))

    def test_a_redirect_is_refused_rather_than_followed(self):
        self.assertIsNone(
            NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://elsewhere.invalid")
        )
        self.client.opener = _Opener(
            error=HTTPError("https://research.example.invalid", 302, "Found", {}, io.BytesIO(b""))
        )
        with self.assertRaises(ServiceUnavailable):
            self.client.submit(self.query)

    def test_a_non_json_body_is_refused(self):
        self.client.opener = _Opener(body="<html>gateway error</html>")
        with self.assertRaises(ServiceUnavailable):
            self.client.submit(self.query)

    def test_an_oversized_response_is_refused_before_parsing(self):
        self.client.opener = _Opener(body=b"{" + b" " * (MAX_RESPONSE + 1) + b"}")
        with self.assertRaises(ServiceUnavailable):
            self.client.submit(self.query)

    def test_a_response_with_fields_the_contract_does_not_define_fails_closed(self):
        body = _result_body(self.query, unexpected_upstream_field="private-note")
        self.client.opener = _Opener(body=body)

        with self.assertRaises(ServiceUnavailable):
            self.client.submit(self.query)

    def test_a_response_for_another_conversation_is_refused(self):
        self.client.opener = _Opener(_result_body(self.query, conversation_id="c" * 32))
        with self.assertRaises(ServiceUnavailable):
            self.client.submit(self.query)


class ResultContractTests(unittest.TestCase):
    def test_unknown_job_status_is_rejected(self):
        with self.assertRaises(ValueError):
            Result(
                project_id="ai26",
                contract_version="ai26-research-v1",
                conversation_id=CID,
                request_id=RID,
                status="queued",
                jobs=[{"task_id": "t", "operation": "collection.discover", "status": "in_progress"}],
            )

    def test_a_non_ai26_result_is_rejected(self):
        with self.assertRaises(ValueError):
            Result(
                project_id="ep24",
                contract_version="ai26-research-v1",
                conversation_id=CID,
                request_id=RID,
                status="answered",
            )


if __name__ == "__main__":
    unittest.main()
