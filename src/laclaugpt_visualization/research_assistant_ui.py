"""Opt-in Cyborg Theorist view; only the authenticated private AI26 UI calls it."""

from __future__ import annotations

import os
from uuid import uuid4

from .research_assistant import (
    Query,
    RequestReference,
    ResearchClient,
    Result,
    ServiceUnavailable,
    enabled,
    job_message,
    principal_id,
    status_message,
)
from .research_conversation import (
    Conversation,
    ConversationError,
    configured_path,
    load_conversation,
    save_conversation,
)
from .research_scope import explicit_scope


def _render_result(st, result):
    st.caption(status_message(result))
    if result.answer:
        # Plain text avoids remote images/HTML in untrusted model output.
        st.text(result.answer)
    if result.cached:
        st.caption(f"Cached · as of {result.answered_at or 'not reported'}")
    if result.coverage:
        st.text(result.coverage)
    for evidence in result.evidence:
        st.text(f"{evidence.kind} · {evidence.record_id} · {evidence.source_url}")
        if evidence.excerpt:
            st.text(evidence.excerpt)
    if result.audit_id:
        st.caption(f"Retrieval audit: {result.audit_id}")
    if result.provenance:
        st.json(result.provenance)
    for job in result.jobs:
        st.caption(f"{job.operation}: {job_message(job)} ({job.task_id})")
        if job.next_attempt_at:
            st.caption(f"Next attempt: {job.next_attempt_at}")


def render_research_assistant(st, settings, filters):
    opted_in = os.environ.get("LACLAUGPT_VIS_RESEARCH_ASSISTANT_ENABLED") == "1"
    if settings.demo_mode or settings.project_id != "ai26" or not opted_in:
        st.info("Private Cyborg Theorist is disabled.")
        return
    # Streamlit OIDC identity, not an editable username or query parameter.
    try:
        user = st.user
        authenticated = bool(user.is_logged_in)
    except (AttributeError, RuntimeError):
        authenticated = False
    if not enabled(
        demo_mode=settings.demo_mode,
        project_id=settings.project_id,
        authenticated=authenticated,
        opted_in=opted_in,
    ):
        st.session_state.pop("ai26_research_assistant", None)
        st.info("Sign in with the configured researcher identity to use this private service.")
        if st.button("Sign in", key="ai26_research_login"):
            try:
                st.login()
            except Exception:  # noqa: BLE001 - keep provider error details private
                st.error("Researcher authentication is not configured.")
        return
    try:
        principal = principal_id(str(user.get("iss") or ""), str(user.get("sub") or ""))
        client = ResearchClient.from_environment(principal)
    except (ValueError, PermissionError):
        st.error("Private research identity or service configuration is missing.")
        return

    state_key = "ai26_research_assistant"
    state = st.session_state.get(state_key)
    if not state or state["principal"] != principal:
        conversation = None
        path = configured_path()
        if path is not None:
            try:
                conversation = load_conversation(path)
            except ConversationError as exc:
                # Do not silently start fresh: pending requests would become unreachable.
                st.warning(f"Stored conversation not restored: {exc}")
        state = {
            "principal": principal,
            "conversation": conversation.conversation_id if conversation else uuid4().hex,
            "turns": [],
            "store": conversation,
            "store_path": path,
        }
        if conversation:
            for turn in conversation.pending():
                st.caption(f"Unresolved request from a previous session: {turn.request_id}")
        st.session_state[state_key] = state
    _persist = state.get("store_path") is not None
    st.caption("Private AI26 research · provisional interpretation, evidence and uncertainty")
    if st.button("Reset conversation", key="ai26_research_reset"):
        st.session_state.pop(state_key, None)
        st.rerun()
    if st.button("Sign out", key="ai26_research_logout"):
        st.session_state.pop(state_key, None)
        st.logout()
    with st.expander("Reconnect to a research request"):
        with st.form("ai26_research_reconnect"):
            conversation_id = st.text_input("Conversation ID", max_chars=32)
            request_id = st.text_input("Request ID", max_chars=32)
            lookup = st.form_submit_button("Look up request")
        if lookup:
            state.pop("reconnected", None)
            try:
                reference = RequestReference(conversation_id=conversation_id, request_id=request_id)
                state["reconnected"] = client.status(reference).model_dump(mode="json")
            except ValueError:
                st.warning("Each ID must contain 32 lowercase hexadecimal characters.")
            except ServiceUnavailable:
                st.warning("Request unavailable for this researcher.")
        if state.get("reconnected"):
            _render_result(st, Result.model_validate(state["reconnected"]))
    for turn in state["turns"]:
        query = Query.model_validate(turn["query"])
        with st.chat_message("user"):
            st.text(query.query)
        with st.chat_message("assistant"):
            result = Result.model_validate(turn["result"]) if turn.get("result") else None
            st.caption(f"Conversation ID: {query.conversation_id} · Request ID: {query.request_id}")
            if result is None:
                st.info("Submission not confirmed. Check status or retry with the same request ID.")
            else:
                _render_result(st, result)
            if st.button("Check status", key=f"status-{query.request_id}"):
                try:
                    turn["result"] = client.status(query).model_dump(mode="json")
                except ServiceUnavailable:
                    st.warning("Status unavailable; no completion confirmed.")
                else:
                    store = state.get("store")
                    if store is not None:
                        try:
                            store.record(query.request_id, turn["result"])
                            if state.get("store_path") is not None:
                                save_conversation(store, state["store_path"])
                        except (ConversationError, OSError):
                            pass
                    st.rerun()
            if result is None and st.button("Retry submission", key=f"retry-{query.request_id}"):
                try:
                    turn["result"] = client.submit(query).model_dump(mode="json")
                    st.rerun()
                except ServiceUnavailable:
                    st.warning("Submission not confirmed.")
    with st.expander("Research scope (intersects dashboard filters)"):
        actors = st.text_input("Coded actors (comma-separated)", max_chars=1000)
        formations = st.text_input("Formation candidates (comma-separated)", max_chars=1000)
        signifiers = st.text_input("Empty-signifier candidates (comma-separated)", max_chars=1000)
        arenas = st.text_input("Arenas (comma-separated)", max_chars=1000)
        start = st.date_input("Publication start (UTC)", value=None)
        end = st.date_input("Publication end (inclusive, UTC)", value=None)
    try:
        scope = explicit_scope(filters, actors=actors, formations=formations,
                               signifiers=signifiers, arenas=arenas, start=start, end=end)
    except (ValueError, OverflowError):
        st.error("Research scope is invalid or conflicts with the dashboard filters.")
        return
    if scope:
        st.caption("Active retrieval scope")
        st.json(scope)
    else:
        st.caption("No publication or metadata filter; searches authorized AI26 records.")
    operation = st.radio("Mode", ["research.answer", "rag.retrieve"], horizontal=True)
    language = st.selectbox("Answer language", ["auto", "fi", "en"])
    refresh = st.checkbox("Refresh instead of using cached answer")
    if question := st.chat_input("Ask the AI26 Cyborg Theorist", max_chars=4000):
        if not question.strip():
            st.warning("Enter a research question.")
            return
        query = Query(
            query=question.strip(),
            conversation_id=state["conversation"],
            filters=scope,
            operation=operation,
            language=language,
            refresh=refresh,
        )
        turn = {"query": query.model_dump(mode="json"), "result": None}
        state["turns"].append(turn)
        state["turns"] = state["turns"][-30:]
        store = state.get("store")
        if store is None and state.get("store_path") is not None:
            store = Conversation(conversation_id=state["conversation"])
            state["store"] = store
        if store is not None:
            store.add(query.request_id, query.query, operation=query.operation)
        try:
            turn["result"] = client.submit(query).model_dump(mode="json")
        except ServiceUnavailable:
            pass
        if store is not None and turn["result"] is not None:
            try:
                store.record(query.request_id, turn["result"])
            except ConversationError:
                pass
        if store is not None and state.get("store_path") is not None:
            try:
                save_conversation(store, state["store_path"])
            except OSError:
                st.caption("Conversation could not be saved; the ids above are still current.")
        st.rerun()

