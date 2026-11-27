"""Policy Violation Board and Evaluation Router with Violation Persistence and History."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.auth import get_current_user
from app.db.session import get_connection
from app.policy.engine import DISCLOSURE_TEXT, evaluate_policies, load_policy_config
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/policies",
    tags=["policies"],
    dependencies=[Depends(require_self_flag("flagatlas_policy_engine"))],
)


def get_stored_violations(include_resolved: bool = True) -> list[dict[str, Any]]:
    """Fetch violations from policy_violations table."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        if include_resolved:
            cur.execute("SELECT * FROM policy_violations ORDER BY last_seen DESC")
        else:
            cur.execute("SELECT * FROM policy_violations WHERE status = 'open' ORDER BY last_seen DESC")
        rows = cur.fetchall()
        res = []
        for r in rows:
            remed = {}
            if r["remediation"]:
                try:
                    remed = json.loads(r["remediation"])
                except Exception:
                    remed = {}
            res.append(
                {
                    "violation_id": r["id"],
                    "rule_id": r["rule_id"],
                    "rule_name": r["rule_name"],
                    "severity": r["severity"],
                    "flag_name": r["flag_name"],
                    "environment": r["environment"],
                    "message": r["message"],
                    "first_seen": r["first_seen"],
                    "last_seen": r["last_seen"],
                    "resolved_at": r["resolved_at"],
                    "status": r["status"],
                    "auto_revert": bool(r["auto_revert"]),
                    "auto_reverted": bool(r["auto_reverted"]),
                    "loop_guarded": bool(r["loop_guarded"]),
                    "remediation": remed,
                }
            )
        return res
    finally:
        conn.close()


@router.get("")
def get_policies(
    history: bool = Query(False),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Return all configured YAML security/governance policies, disclosure text, and violations."""
    config = load_policy_config()
    evaluation = evaluate_policies(auto_revert_enabled=False)
    rules = config.get("rules", [])
    violations = evaluation.get("violations", [])

    history_violations = get_stored_violations(include_resolved=True) if history else []

    return {
        "disclosure": DISCLOSURE_TEXT,
        "rules": rules,
        "active_rules": rules,
        "policies": rules,
        "violations": violations,
        "history": history_violations,
        "results": violations,
        "items": violations,
        "total_rules": len(rules),
        "total_violations": len(violations),
    }


@router.post("/evaluate")
def evaluate_policy_board(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Evaluate YAML rules against current inventory and execute live auto-revert loop guard."""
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
