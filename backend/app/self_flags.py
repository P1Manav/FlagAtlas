"""FlagAtlas Self-Flags Canonical Definitions and Route Gating."""

from __future__ import annotations

import logging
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
}

# In-memory cached states (default to enabled)
_SELF_FLAG_STATES: dict[str, bool] = {name: True for name in CANONICAL_SELF_FLAGS}


def set_self_flag_state(name: str, enabled: bool) -> None:
    """Explicitly override a self-flag state in memory (used for tests and live sync)."""
    if name in CANONICAL_SELF_FLAGS:
        _SELF_FLAG_STATES[name] = bool(enabled)


def get_self_flag_states() -> dict[str, bool]:
    """Return the current active self-flag states."""
    return dict(_SELF_FLAG_STATES)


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
