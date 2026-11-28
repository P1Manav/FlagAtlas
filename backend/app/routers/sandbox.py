"""Sandbox Lab and Flag Postman Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth import get_current_user
from app.config import settings
from app.sandbox.runner import run_sandbox_postman, run_sandbox_test
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/sandbox",
    tags=["sandbox"],
    dependencies=[Depends(require_self_flag("flagatlas_sandbox_lab"))],
)


def _check_public_demo() -> None:
    if settings.flagatlas_public_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="public demo is read-only",
        )


class SandboxRunRequest(BaseModel):
    target_url: str
    test_type: str


class SandboxPostmanRequest(BaseModel):
    target_url: str
    endpoint: str
    flag_name: str
    environment: str


@router.post("/run")
def sandbox_run(req: SandboxRunRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Execute misuse, tamper, or rate-limit security tests against localhost targets."""
    _check_public_demo()
    return run_sandbox_test(target_url=req.target_url, test_type=req.test_type)


@router.post("/postman")
def sandbox_postman(req: SandboxPostmanRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Diff target endpoint behavior with flag ON vs OFF and restore state via Action Service."""
    _check_public_demo()
    return run_sandbox_postman(
        target_url=req.target_url,
        endpoint=req.endpoint,
        flag_name=req.flag_name,
        environment=req.environment,
        username=current_user,
    )
