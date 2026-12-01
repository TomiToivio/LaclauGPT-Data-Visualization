"""Display snapshot metadata and optional Redis worker health without exposing secrets."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from laclaugpt_visualization.ai26_control import _redis_client, ai26_redis_contract
from laclaugpt_visualization.ai26_database import LiveSnapshot, ai26_collection_names
from laclaugpt_visualization.ai26_monitor_page import FRESHNESS_WARNING_HOURS
from laclaugpt_visualization.config import Settings
from laclaugpt_visualization.worker_status import RedisOperationalStatus


def _diagnostics(settings: Settings, snapshot: LiveSnapshot, frame: pd.DataFrame) -> None:
    st.json(
        {
            "project_id": settings.project_id,
            "loaded_at": snapshot.loaded_at,
            "newest_analyzed_at": snapshot.newest_analyzed_at,
            "analyzed_age_hours": snapshot.analyzed_age_hours,
            "query_ms": snapshot.query_ms,
            "page_size": snapshot.page_size,
            "loaded_records": len(frame),
            "freshness_warning_hours": FRESHNESS_WARNING_HOURS,
            "mongo_collections": ai26_collection_names(settings),
            "redis_contract": ai26_redis_contract(settings),
            "safe_config": settings.safe_summary(),
        }
    )
    if settings.messaging_backend == "redis" and settings.redis_url:
        try:
            import redis

            status = RedisOperationalStatus(
                _redis_client(settings),
                prefix=settings.redis_key_prefix,
                heartbeat_ttl_seconds=settings.redis_heartbeat_ttl_seconds,
                event_limit=settings.redis_event_limit,
                error_types=(
                    redis.exceptions.RedisError,
                    ConnectionError,
                    OSError,
                    TimeoutError,
                    TypeError,
                    ValueError,
                ),
            ).snapshot(settings.project_id)
            st.json(
                {
                    "redis_available": status.available,
                    "workers": len(status.workers),
                    "events": len(status.events),
                    "note": status.note,
                }
            )
        except (ImportError, ConnectionError, OSError, TimeoutError, TypeError, ValueError) as exc:
            st.warning(f"Redis diagnostics unavailable: {type(exc).__name__}")
    st.caption(
        "This dashboard assumes host/network-level access control. Do not expose it to the public "
        "Internet without authentication or reverse-proxy access control."
    )
