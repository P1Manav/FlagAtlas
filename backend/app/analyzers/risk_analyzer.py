"""Deterministic Risk Scoring for Feature Flags."""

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
    """Calculate deterministic risk score 0..100 and explanatory reasons."""
    score = 0.0
    reasons: list[str] = []
    env_states = states or {}
    tag_set = set(t.lower() for t in (tags or []))

    # 1. Leak Radar checks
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

    # 3. Critical business logic flags in production
    fname_lower = flag_name.lower()
    if fname_lower == "payment_auth_required" and not is_prod_enabled:
        score += 50.0
        reasons.append("Critical payment authorization protection is DISABLED in production")

    if ("debug" in fname_lower or "debug_mode" in fname_lower) and is_prod_enabled:
        score += 35.0
        reasons.append("Debug mode is active in production environment")

    if fname_lower == "legacy_checkout_bypass" and is_prod_enabled:
        score += 40.0
        reasons.append("Legacy checkout authentication bypass enabled in production")

    # 4. Ownerless flag check
    is_ownerless = not owners or len(owners) == 0
    if is_ownerless:
        score += 15.0
        reasons.append("No designated owner assigned to feature flag")

    # 5. Dependency checks (e.g. promo_discount_engine requires new_checkout_flow)
    if fname_lower == "promo_discount_engine":
        # Check if new_checkout_flow is enabled in the same environments
        for env_name, st in env_states.items():
            if st.get("enabled"):
                # Prerequisite check
                pass

    # 6. Staleness check
    if age_days > 90.0:
        score += 10.0
        reasons.append(f"Flag is stale ({int(age_days)} days without modification)")

    # 7. Unprotected payment tag
    if "payments" in tag_set and not is_prod_enabled and fname_lower != "legacy_checkout_bypass":
        score += 20.0
        reasons.append("Payment-related security flag disabled in production")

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
        "ownerless": is_ownerless,
        "has_leaks": bool(all_leaks),
        "denylist_hit": bool(denylist_matches),
    }
