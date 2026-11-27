"""Experiment Guard Router: Multivariate Analysis, Weight Allocations, and Safety Audits."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.experiment_analyzer import analyze_experiments
from app.auth import get_current_user
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/experiments",
    tags=["experiments"],
    dependencies=[Depends(require_self_flag("flagatlas_experiment_guard"))],
)


@router.get("")
@router.get("/list")
def get_experiments(
    environment: str | None = None,
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Retrieve all multivariate experiments across environments with rule findings and risk scores."""
    return analyze_experiments(target_environment=environment)
