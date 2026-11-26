"""Policy Violation Board and Evaluation Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.policy.engine import DISCLOSURE_TEXT, evaluate_policies, load_policy_config

router = APIRouter(prefix="/api/policies", tags=["policies"])


@router.get("")
def get_policies(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return all configured YAML security/governance policies, disclosure text, and active violations."""
    config = load_policy_config()
    evaluation = evaluate_policies(auto_revert_enabled=False)
    rules = config.get("rules", [])
    violations = evaluation.get("violations", [])

    return {
        "disclosure": DISCLOSURE_TEXT,
        "rules": rules,
        "policies": rules,
        "violations": violations,
        "results": violations,
        "items": violations,
        "total_rules": len(rules),
        "total_violations": len(violations),
    }


@router.post("/evaluate")
def evaluate_policy_board(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Evaluate YAML rules against current inventory and execute auto-revert loop guard."""
    evaluation = evaluate_policies(auto_revert_enabled=True)
    violations = evaluation.get("violations", [])
    return {
        "disclosure": DISCLOSURE_TEXT,
        "rules": evaluation.get("rules", []),
        "violations": violations,
        "results": violations,
        "items": violations,
        "total_violations": len(violations),
        "status": "evaluated",
    }
