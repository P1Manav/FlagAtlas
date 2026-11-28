"""AI Agent Chat Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.ai.service import ai_service
from app.auth import get_current_user, get_optional_current_user
from app.self_flags import require_self_flag

router = APIRouter(prefix="/api/ai", tags=["ai"])


class ChatRequest(BaseModel):
    question: str | None = None


@router.get("/health")
def health(current_user: str | None = Depends(get_optional_current_user)) -> dict[str, Any]:
    """Return AI service health.
    When unauthenticated, return only {"status": ...}.
    Authenticated callers get the full model and URL details.
    """
    full_health = ai_service.check_health()
    if not current_user:
        return {"status": full_health.get("status", "ok")}
    return full_health


@router.get("/suggestions", dependencies=[Depends(require_self_flag("flagatlas_ai_chat"))])
def suggestions(
    flag_name: str | None = None,
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Return rule-grounded governance and safety suggestions from policy and scanner evidence."""
    return {"suggestions": ai_service.suggest_improvements(flag_name=flag_name)}


@router.post("/chat", dependencies=[Depends(require_self_flag("flagatlas_ai_chat"))])
def chat(req: ChatRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Provide grounded, read-only AI answers with file:line citations and template fallback."""
    q = (req.question or "").strip()
    if not q:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Question field is required and cannot be empty",
        )

    if len(req.question or "") > 10000:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Question exceeds maximum allowed length of 10,000 characters",
        )

    try:
        res = ai_service.ask(q)
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
