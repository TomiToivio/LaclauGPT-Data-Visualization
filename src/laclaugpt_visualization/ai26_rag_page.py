"""Send questions to upstream RAG and display responses and evidence references."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import streamlit as st

from laclaugpt_visualization.ai26_control import RedisAI26ControlPlane, _redis_client
from laclaugpt_visualization.config import Settings


def _rag(settings: Settings, filters: Mapping[str, Any]) -> None:
    st.caption(
        "RAG is an upstream service. This panel sends project-scoped Redis Stream requests and "
        "renders only returned evidence references."
    )
    if settings.messaging_backend != "redis" or not settings.redis_url:
        st.info("RAG messaging is disabled in this deployment.")
        return
    control = RedisAI26ControlPlane(_redis_client(settings), settings)
    history = st.session_state.setdefault("ai26_rag_history", [])
    for item in history[-20:]:
        with st.chat_message(item["role"]):
            st.write(item["content"])
            if item.get("evidence"):
                st.json(item["evidence"])
    if question := st.chat_input("Ask about analyzed AI26 data"):
        request_id = control.rag_request(question, actor="dashboard-researcher", filters=filters)
        history.append({"role": "user", "content": question, "correlation_id": request_id})
        st.session_state["ai26_rag_pending"] = request_id
        st.rerun()
    if pending := st.session_state.get("ai26_rag_pending"):
        response = control.rag_response(pending)
        if response:
            history.append(
                {
                    "role": "assistant",
                    "content": response.get("answer")
                    or response.get("text")
                    or "RAG returned a response without answer text.",
                    "evidence": response.get("evidence")
                    or response.get("sources")
                    or response.get("references")
                    or [],
                }
            )
            st.session_state.pop("ai26_rag_pending", None)
            st.rerun()
        st.info(f"Waiting for RAG response · correlation_id={pending}")
