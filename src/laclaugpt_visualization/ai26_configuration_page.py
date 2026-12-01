"""Display safe settings and submit explicitly confirmed configuration proposals."""

from __future__ import annotations

import json

import streamlit as st

from laclaugpt_visualization.ai26_control import (
    MUTABLE_VISUALIZATION_SETTINGS,
    RedisAI26ControlPlane,
    _redis_client,
)
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.integrations.hermes import inspect_effective_config


def _configuration(settings: Settings) -> None:
    st.caption(
        "Only explicitly safe Visualization settings can be proposed here. Secrets and upstream "
        "Analysis/Collection settings remain read-only."
    )
    st.json(inspect_effective_config(settings))
    if settings.messaging_backend != "redis" or not settings.redis_url:
        st.info("Redis control plane is disabled; effective configuration is read-only.")
        return
    control = RedisAI26ControlPlane(_redis_client(settings), settings)
    st.markdown("#### Distributed Visualization configuration")
    st.json(control.effective_visualization_config())
    field = st.selectbox("Mutable setting", sorted(MUTABLE_VISUALIZATION_SETTINGS))
    value = st.text_input("Proposed JSON value", value="null")
    reason = st.text_input("Reason for change")
    confirmed = st.checkbox("I confirm publishing this project-scoped configuration proposal")
    if st.button("Publish configuration proposal", disabled=not confirmed):
        request_id = control.publish_visualization_config(
            {field: json.loads(value)},
            actor="dashboard-researcher",
            reason=reason,
        )
        st.success(
            f"Published config event {request_id}. The receiving module must validate/apply it."
        )
