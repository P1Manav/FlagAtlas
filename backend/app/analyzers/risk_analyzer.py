"""Deterministic Risk Scoring for Feature Flags Driven by Tags, Endpoints, and Dependencies."""

from __future__ import annotations

from typing import Any

from app.analyzers.leak_radar import check_denylist, scan_for_leaks


def evaluate_flag_risk(
    flag_name: str,
    description: str = "",
    owners: list[Any] | None = None,
    tags: list[str] | None = None,
    states: dict[str, dict[str, Any]] | None = None,
    dependencies: list[dict[str, Any]] | None = None,
    code_refs: list[dict[str, Any]] | None = None,
    age_days: float = 0.0,
) -> dict[str, Any]:
    """Calculate deterministic risk score 0..100 based on functional tags, code endpoints, leaks, and dependencies."""
    score = 0.0
    reasons: list[str] = []
    env_states = states or {}
    tag_set = set(str(t.get("label") if isinstance(t, dict) else t).lower() for t in (tags or []))
    fname_lower = flag_name.lower()

    # 1. Leak Radar checks: secrets and PII in description or values
    desc_leaks = scan_for_leaks(description, f"flag:{flag_name}:description")
    val_leaks: list[dict[str, Any]] = []
    for env_name, st in env_states.items():
        v = str(st.get("feature_state_value") or "")
        val_leaks.extend(scan_for_leaks(v, f"flag:{flag_name}:{env_name}:value"))

    all_leaks = desc_leaks + val_leaks
    has_secret = any(l["category"] == "secret" for l in all_leaks)
    has_pii = any(l["category"] == "pii" for l in all_leaks)

    if has_secret:
        score += 45.0
        reasons.append("Credential or secret detected in flag definition or environment state value")
    if has_pii:
        score += 30.0
        reasons.append("Personally Identifiable Information (PII) detected in flag value")

    # 2. Denylist check
    denylist_matches = check_denylist(flag_name, description)
    is_prod_enabled = bool(env_states.get("production", {}).get("enabled", False))
    if denylist_matches and is_prod_enabled:
        score += 30.0
        reasons.append(f"Unreleased codename {denylist_matches[0]['matched']!r} enabled in production")

    # 3. Code Scanner classification: does this flag guard critical endpoints?
    refs = code_refs or []
    guarded_categories = set()
    for ref in refs:
        route = str(ref.get("route") or "").lower()
        if any(k in route for k in ("payment", "pay", "checkout")):
            guarded_categories.add("payment")
        if any(k in route for k in ("admin", "stats", "management")):
            guarded_categories.add("admin")
        if any(k in route for k in ("auth", "login", "session")):
            guarded_categories.add("auth")

    # Payment guard protection check
    is_payment_flag = "payments" in tag_set or "payment" in guarded_categories or "payment" in fname_lower
    is_auth_guard = "auth" in fname_lower or "guard" in fname_lower
    if is_payment_flag and is_auth_guard and not is_prod_enabled:
        score += 50.0
        reasons.append("Critical payment authorization protection is DISABLED in production")
    elif is_payment_flag and not is_prod_enabled:
        score += 20.0
        reasons.append("Payment-related security flag disabled in production")

    # Debug mode in production
    is_debug = "debug" in tag_set or "debug" in fname_lower
    if is_debug and is_prod_enabled:
        score += 35.0
        reasons.append("Debug mode is active in production environment")

    # Auth bypass enabled in production
    is_bypass = "bypass" in fname_lower or "override" in fname_lower
    if is_bypass and is_prod_enabled:
        score += 40.0
        reasons.append("Authentication bypass or security override enabled in production")

    # 4. Ownerless flag check
    is_ownerless = not owners or len(owners) == 0
    if is_ownerless:
        score += 15.0
        reasons.append("No designated owner assigned to feature flag")

    # 5. Dependency checks: verify prerequisite dependencies are met
    deps = dependencies or []
    for dep in deps:
        req_flag = dep.get("flag")
        if req_flag:
            for env_name, st in env_states.items():
                if st.get("enabled"):
                    # Check if prerequisite flag status is recorded in dep or if disabled
                    if dep.get("prerequisite_enabled") is False:
                        score += 30.0
                        reasons.append(f"Prerequisite flag '{req_flag}' is disabled while '{flag_name}' is enabled in {env_name}")
                        break

    # 6. Staleness check based on creation date or last ledger change
    if age_days > 90.0:
        score += 10.0
        reasons.append(f"Flag is stale ({int(age_days)} days without modification)")

    final_score = min(100.0, max(0.0, round(score, 1)))

    if final_score >= 70.0:
        level = "critical"
    elif final_score >= 40.0:
        level = "high"
    elif final_score >= 20.0:
        level = "medium"
    else:
        level = "low"

    return {
        "risk_score": final_score,
        "risk_level": level,
        "risk_reasons": reasons,
        "reasons": reasons,
        "ownerless": is_ownerless,
        "has_leaks": bool(all_leaks),
        "denylist_hit": bool(denylist_matches),
    }
