"""FlagAtlas Self-Flags Canonical Definitions, Background Sync, and Route Gating."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import HTTPException, status

logger = logging.getLogger("flagatlas.self_flags")

# Canonical 10 self-flags shared across seed, backend, and frontend
CANONICAL_SELF_FLAGS: dict[str, str] = {
    "flagatlas_leak_radar": "Enable Leak Radar module in FlagAtlas",
    "flagatlas_policy_engine": "Enable YAML Policy Violation Board",
    "flagatlas_flow_routes": "Enable Interactive React Flow Routes",
    "flagatlas_attack_graph": "Enable Attack Surface Graph",
    "flagatlas_ai_chat": "Enable Local AI Agent Chat (P1)",
    "flagatlas_incidents": "Enable Incident Correlator View (P1)",
    "flagatlas_constellation_3d": "Enable Constellation Map (P1)",
    "flagatlas_access_graph": "Enable Access & Key Graph (P1)",
    "flagatlas_targeting_check": "Enable Sensitive Targeting & Audience Breakdown (P1)",
    "flagatlas_sandbox_lab": "Enable Localhost-Allowlisted Sandbox Lab (P2)",
    "flagatlas_experiment_guard": "Enable Experiment Guard module in FlagAtlas",
}

# In-memory cached states (default to enabled)
_SELF_FLAG_STATES: dict[str, bool] = {name: True for name in CANONICAL_SELF_FLAGS}
_SELF_FLAG_VALUES: dict[str, Any] = {name: None for name in CANONICAL_SELF_FLAGS}
_LAST_SYNC_AT: str | None = None
_LAST_SYNC_MONOTONIC: float | None = None
_LAST_SYNC_ERROR: str | None = None
_SELF_FEAT_ID_TO_NAME: dict[int, str] = {}
STALE_THRESHOLD_SECONDS = 30.0


def set_self_flag_state(name: str, enabled: bool, value: Any = None) -> None:
    """Explicitly override a self-flag state in memory (used for tests and live sync)."""
    if name in CANONICAL_SELF_FLAGS:
        _SELF_FLAG_STATES[name] = bool(enabled)
        _SELF_FLAG_VALUES[name] = value


def get_self_flag_states() -> dict[str, bool]:
    """Return the current active self-flag states."""
    return dict(_SELF_FLAG_STATES)


def get_self_flag_status() -> dict[str, Any]:
    """Return self-flag states plus sync freshness and error diagnostics."""
    now_mono = time.monotonic()
    stale = True
    age_seconds: float | None = None
    if _LAST_SYNC_MONOTONIC is not None:
        age_seconds = round(now_mono - _LAST_SYNC_MONOTONIC, 1)
        stale = age_seconds > STALE_THRESHOLD_SECONDS or _LAST_SYNC_ERROR is not None

    flags_map = {
        name: {"enabled": _SELF_FLAG_STATES[name], "value": _SELF_FLAG_VALUES.get(name)}
        for name in CANONICAL_SELF_FLAGS
    }
    bool_map = {name: _SELF_FLAG_STATES[name] for name in CANONICAL_SELF_FLAGS}
    return {
        "flags": flags_map,
        "last_sync_at": _LAST_SYNC_AT,
        "age_seconds": age_seconds,
        "stale": stale,
        "last_error": _LAST_SYNC_ERROR,
        **bool_map,
    }


def refresh_self_flags() -> dict[str, Any]:
    """Poll Flagsmith self-flags project and update in-memory gating state without swallowing errors."""
    global _LAST_SYNC_AT, _LAST_SYNC_MONOTONIC, _LAST_SYNC_ERROR
    from app.collector.client import FlagsmithAdminClient
    from app.config import settings

    client = FlagsmithAdminClient()
    try:
        states: list[dict[str, Any]] = []
        self_env_key = (getattr(settings, "flagatlas_self_env_key", "") or "").strip()
        if self_env_key:
            states = client.get_env_feature_states(self_env_key, resolve_names=False)
            missing = any(isinstance(st.get("feature"), int) and not st.get("feature_name") and int(st["feature"]) not in _SELF_FEAT_ID_TO_NAME for st in states)
            if missing:
                projects = client.get_projects(auth_type="token") or client.get_projects()
                self_proj = next(
                    (p for p in projects if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()),
                    None,
                )
                if self_proj:
                    feats = client.get_features(int(self_proj["id"]), auth_type="token") or client.get_features(int(self_proj["id"]))
                    for pf in feats:
                        if "id" in pf and "name" in pf:
                            _SELF_FEAT_ID_TO_NAME[int(pf["id"])] = str(pf["name"])
        else:
            projects = client.get_projects(auth_type="token") or client.get_projects()
            self_proj = next(
                (p for p in projects if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()),
                None,
            )
            if self_proj:
                feats = client.get_features(int(self_proj["id"]), auth_type="token") or client.get_features(int(self_proj["id"]))
                for pf in feats:
                    if "id" in pf and "name" in pf:
                        _SELF_FEAT_ID_TO_NAME[int(pf["id"])] = str(pf["name"])
                envs = client.get_environments(int(self_proj["id"]), auth_type="token") or client.get_environments(int(self_proj["id"]))
                if envs:
                    states = client.get_env_feature_states(envs[0]["api_key"], resolve_names=False)

        for st in states:
            feat = st.get("feature")
            if isinstance(feat, dict):
                fname = feat.get("name")
            elif st.get("feature_name"):
                fname = st.get("feature_name")
            elif isinstance(feat, int):
                fname = _SELF_FEAT_ID_TO_NAME.get(feat)
            else:
                fname = None
            if fname and fname in CANONICAL_SELF_FLAGS:
                set_self_flag_state(
                    fname,
                    bool(st.get("enabled", False)),
                    st.get("feature_state_value"),
                )

        _LAST_SYNC_AT = datetime.now(timezone.utc).isoformat()
        _LAST_SYNC_MONOTONIC = time.monotonic()
        _LAST_SYNC_ERROR = None
    except Exception as exc:
        _LAST_SYNC_ERROR = f"{type(exc).__name__}: {exc}"
        logger.warning("Self-flags refresh from Flagsmith failed (keeping last known state): %s", _LAST_SYNC_ERROR)

    return get_self_flag_status()


def is_self_flag_enabled(flag_name: str) -> bool:
    """Check if a specific self-flag is enabled."""
    return _SELF_FLAG_STATES.get(flag_name, True)


def require_self_flag(flag_name: str) -> Callable[[], None]:
    """FastAPI dependency to guard a router when its governing self-flag is disabled."""
    def dependency() -> None:
        if not is_self_flag_enabled(flag_name):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Module '{flag_name}' is disabled via self-flags",
            )
    return dependency
