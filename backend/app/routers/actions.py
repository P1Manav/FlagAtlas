"""Action Service Router: The Sole Component Authorized to Write to Flagsmith."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.actions.service import (
    apply_action,
    approve_action,
    preview_action,
    undo_action,
)
from app.auth import get_current_user

router = APIRouter(prefix="/api/actions", tags=["actions"])


class PreviewRequest(BaseModel):
    feature_state_id: int
    environment: str
    enabled: bool
    feature_state_value: Any = None
    reason: str = ""


class DiffBoundRequest(BaseModel):
    diff_id: str
    diff_hash: str


@router.post("/preview")
def preview(req: PreviewRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Generate preview diff without mutating Flagsmith."""
    return preview_action(
        feature_state_id=req.feature_state_id,
        environment=req.environment,
        enabled=req.enabled,
        feature_state_value=req.feature_state_value,
        reason=req.reason,
    )


@router.post("/approve")
def approve(req: DiffBoundRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Bind authenticated approval to the exact diff hash."""
    return approve_action(
        diff_id=req.diff_id,
        diff_hash=req.diff_hash,
        username=current_user,
    )


@router.post("/apply")
def apply(req: DiffBoundRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Execute pre-checks (drift, migration gatekeeper), mutate Flagsmith, verify, and log to ledger."""
    return apply_action(
        diff_id=req.diff_id,
        diff_hash=req.diff_hash,
        username=current_user,
    )


@router.post("/undo/{action_id}")
def undo(action_id: str, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Revert previously applied action back to its prior state in Flagsmith and log to ledger."""
    return undo_action(
        action_id=action_id,
        username=current_user,
    )
