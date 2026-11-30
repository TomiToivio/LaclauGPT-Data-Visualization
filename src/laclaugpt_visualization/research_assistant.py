"""Thin authenticated client for the proposed Analysis-owned AI26 agent service.

No browser-to-database access, local answer cache, inference or Redis payloads.
The service must authenticate the delegated principal and enforce project,
session, report and job ownership independently of this client.
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr

VERSION = "ai26-research-v1"
MAX_RESPONSE = 2_000_000


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequestReference(Contract):
    conversation_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")

    project_id: Literal["ai26"] = "ai26"
    contract_version: Literal["ai26-research-v1"] = VERSION


class Query(RequestReference):
    operation: Literal["research.answer", "rag.retrieve"] = "research.answer"
    query: str = Field(min_length=1, max_length=4000)
    request_id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[a-f0-9]{32}$")
    filters: dict[str, list[str] | str | None] = Field(default_factory=dict)
    language: Literal["fi", "en", "auto"] = "auto"
    refresh: bool = False
    top_k: int = Field(default=12, ge=1, le=50)
    depth: int = Field(default=2, ge=1, le=5)


class Evidence(Contract):
    record_id: str
    source_url: str
    excerpt: str = Field(default="", max_length=4000)
    kind: Literal["participant", "human_fieldnote", "agent_fieldnote", "background",
                  "derived", "reviewed"] = "participant"


class Job(Contract):
    task_id: str = Field(pattern=r"^[a-zA-Z0-9._:-]{1,128}$")
    operation: Literal["research.answer", "rag.retrieve", "collection.discover",
                       "collection.submit_urls", "analysis.summarize", "analysis.trends"]
    status: Literal["queued", "running", "deferred", "succeeded", "failed", "cancelled"]
    next_attempt_at: AwareDatetime | None = None


class Result(Contract):
    project_id: Literal["ai26"]
    contract_version: Literal["ai26-research-v1"]
    conversation_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    request_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    status: Literal["answered", "insufficient_evidence", "queued", "busy", "offline",
                    "failed", "retrieval_only"]
    answer: str = Field(default="", max_length=50000)
    evidence: list[Evidence] = Field(default_factory=list, max_length=100)
    jobs: list[Job] = Field(default_factory=list, max_length=20)
    cached: bool = False
    answered_at: AwareDatetime | None = None
    audit_id: str | None = None
    coverage: str = ""
    provenance: dict[str, str] = Field(default_factory=dict)


class ServiceUnavailable(RuntimeError):
    """Do not disclose private endpoint or upstream error body in the UI."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def principal_id(issuer: str, subject: str) -> str:
    if not issuer or not subject:
        raise PermissionError("Verified issuer and subject required")
    return hashlib.sha256(json.dumps([issuer, subject]).encode()).hexdigest()


def enabled(*, demo_mode: bool, project_id: str, authenticated: bool, opted_in: bool) -> bool:
    return (not demo_mode and project_id == "ai26" and authenticated and opted_in)


class ResearchClient:
    """Server-side TLS client. Private bearer credential never reaches browser code."""

    def __init__(self, endpoint: str, token: SecretStr, principal: str, *, timeout: float = 5):
        parsed = urlsplit(endpoint)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.password or parsed.query or parsed.fragment):
            raise ValueError("Research service must be a private HTTPS endpoint")
        if not token.get_secret_value() or not principal:
            raise PermissionError("Missing service identity")
        if not 0 < timeout <= 10:
            raise ValueError("Request timeout must be bounded")
        self.endpoint = endpoint.rstrip("/")
        self.token = token
        self.principal = principal
        self.timeout = timeout
        self.opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))

    @classmethod
    def from_environment(cls, principal: str):
        endpoint = os.environ.get("LACLAUGPT_VIS_RESEARCH_SERVICE_URL", "")
        token = SecretStr(os.environ.get("LACLAUGPT_VIS_RESEARCH_SERVICE_TOKEN", ""))
        return cls(endpoint, token, principal)

    def _call(self, path: str, payload: dict) -> dict:
        request = Request(
            self.endpoint + path, data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.token.get_secret_value(),
                     "X-AI26-Principal": self.principal},
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                data = response.read(MAX_RESPONSE + 1)
            if len(data) > MAX_RESPONSE:
                raise ValueError("Response too large")
            value = json.loads(data)
            if not isinstance(value, dict):
                raise ServiceUnavailable("Invalid research service response")
            return value
        except (HTTPError, URLError, OSError, ValueError) as exc:
            raise ServiceUnavailable("Research service unavailable or rejected the request") from exc

    def submit(self, query: Query) -> Result:
        return self._result("/v1/research/query", query, query.model_dump(mode="json"))

    def status(self, query: RequestReference) -> Result:
        payload = query.model_dump(mode="json", include=set(RequestReference.model_fields))
        return self._result("/v1/research/status", query, payload)

    def _result(self, path: str, query: RequestReference, payload: dict) -> Result:
        try:
            result = Result.model_validate(self._call(path, payload))
        except ValueError as exc:
            raise ServiceUnavailable("Invalid research service response") from exc
        if (result.request_id != query.request_id
                or result.conversation_id != query.conversation_id):
            raise ServiceUnavailable("Mismatched response identity")
        return result


def status_message(result: Result) -> str:
    if result.status == "offline":
        return "No compatible Hermes agent is currently online. Direct retrieval may still be available."
    if result.status == "busy":
        return "All compatible Hermes agents are busy."
    if result.status == "queued":
        return "Request queued. Refresh status without waiting for an agent."
    if result.status == "insufficient_evidence":
        return "Insufficient evidence in the current knowledge base."
    if result.status == "retrieval_only":
        return "Direct RAG retrieval only; not a Hermes-generated answer."
    if result.status == "failed":
        return "Research request failed. No answer has been verified."
    return "Cached answer" if result.cached else "Research answer"


def job_message(job: Job) -> str:
    if job.status == "deferred":
        return "Research request queued; awaiting an available agent."
    if job.status == "queued":
        return "Research request queued."
    if job.status == "running":
        return "Agent investigating."
    return {"succeeded": "Job completed.", "failed": "Job failed.",
            "cancelled": "Job cancelled."}[job.status]
