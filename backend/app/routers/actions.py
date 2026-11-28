"""Action Service Router: The Sole Component Authorized to Write to Flagsmith."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.actions.service import (
    apply_action,
    approve_action,
    preview_action,
    undo_action,
)
from app.auth import get_current_user
from app.config import settings
from app.db.session import get_connection
import time
from collections import defaultdict

router = APIRouter(prefix="/api/actions", tags=["actions"])

# In-memory sliding-window rate limiter (30 requests/min per actor)
_ACTION_RATE_LIMIT_STORE: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_WINDOW = 60.0
_RATE_LIMIT_MAX_REQUESTS = 30


def _check_rate_limit(actor: str) -> None:
    now = time.monotonic()
    timestamps = _ACTION_RATE_LIMIT_STORE[actor]
    valid = [ts for ts in timestamps if now - ts < _RATE_LIMIT_WINDOW]
    if len(valid) >= _RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Action Service rate limit exceeded ({_RATE_LIMIT_MAX_REQUESTS} mutations/min). Please slow down.",
        )
    valid.append(now)
    _ACTION_RATE_LIMIT_STORE[actor] = valid


class PreviewRequest(BaseModel):
    feature_state_id: int | None = None
    flag_name: str | None = None
    environment: str
    enabled: bool | None = None
    target_state: dict[str, Any] | None = None
    feature_state_value: Any = None
    reason: str = ""


class DiffBoundRequest(BaseModel):
    diff_id: str | None = None
    token: str | None = None
    diff_hash: str


class UndoBodyRequest(BaseModel):
    token: str | None = None
    action_id: str | None = None


def _resolve_feature_state_and_env(req: PreviewRequest) -> tuple[int, str, bool, Any]:
    target_enabled = req.enabled
    target_val = req.feature_state_value
    if target_enabled is None and isinstance(req.target_state, dict):
        if "enabled" in req.target_state:
            target_enabled = bool(req.target_state["enabled"])
        if target_val is None and "value" in req.target_state:
            target_val = req.target_state.get("value")
    if target_enabled is None:
        target_enabled = False

    if req.feature_state_id is not None:
        return req.feature_state_id, req.environment, bool(target_enabled), target_val

    if not req.flag_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Either feature_state_id or flag_name must be provided",
        )

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT states FROM flag_snapshots WHERE name = ?", (req.flag_name,))
        row = cur.fetchone()
    finally:
        conn.close()

    if not row or not row["states"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flag '{req.flag_name}' not found in synchronized snapshots",
        )
    states = json.loads(row["states"])
    req_env_lower = req.environment.lower()
    env_entry = states.get(req.environment) or next(
        (st for k, st in states.items() if k.lower() == req_env_lower or st.get("environment_key") == req.environment),
        None,
    )
    fs_id = env_entry.get("id") or env_entry.get("feature_state_id")
    if not env_entry or not fs_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment '{req.environment}' state not found for flag '{req.flag_name}'",
        )
    env_key = env_entry.get("environment_key") or req.environment
    if target_val is None:
        target_val = env_entry.get("feature_state_value")
    return int(fs_id), str(env_key), bool(target_enabled), target_val


def _check_public_demo() -> None:
    if settings.flagatlas_public_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="public demo is read-only",
        )


@router.post("/preview")
def preview(req: PreviewRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Generate preview diff without mutating Flagsmith."""
    _check_public_demo()
    _check_rate_limit(current_user)
    fs_id, env_key, enabled, val = _resolve_feature_state_and_env(req)
    return preview_action(
        feature_state_id=fs_id,
        environment=env_key,
        enabled=enabled,
        feature_state_value=val,
        reason=req.reason,
        actor=current_user,
    )


@router.post("/approve")
def approve(req: DiffBoundRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Bind authenticated approval to the exact diff hash."""
    _check_public_demo()
    _check_rate_limit(current_user)
    did = req.diff_id or req.token
    if not did:
        raise HTTPException(status_code=422, detail="diff_id or token is required")
    return approve_action(
        diff_id=did,
        diff_hash=req.diff_hash,
        username=current_user,
    )


@router.post("/apply")
def apply(req: DiffBoundRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Execute pre-checks (drift, migration gatekeeper), mutate Flagsmith, verify, and log to ledger."""
    _check_public_demo()
    _check_rate_limit(current_user)
    did = req.diff_id or req.token
    if not did:
        raise HTTPException(status_code=422, detail="diff_id or token is required")
    return apply_action(
        diff_id=did,
        diff_hash=req.diff_hash,
        username=current_user,
    )


@router.post("/undo")
def undo_body(req: UndoBodyRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Revert previously applied action (body token/action_id alias)."""
    _check_public_demo()
    _check_rate_limit(current_user)
    aid = req.action_id or req.token
    if not aid:
        raise HTTPException(status_code=422, detail="action_id or token is required")
    return undo_action(action_id=aid, username=current_user)


@router.post("/undo/{action_id}")
def undo(action_id: str, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Revert previously applied action back to its prior state in Flagsmith and log to ledger."""
    _check_public_demo()
    _check_rate_limit(current_user)
    return undo_action(
        action_id=action_id,
        username=current_user,
    )
