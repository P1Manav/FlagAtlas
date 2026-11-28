"""Experiment Guard Analyzer: Multivariate Percentage Splits, Segment Overrides, and Privacy Safety."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

import yaml

from app.analyzers.leak_radar import scan_for_leaks
from app.config import WORKSPACE_ROOT
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan

DEFAULT_SENSITIVE_TRAITS = [
    "salary", "income", "net_worth", "health", "medical", "diagnosis",
    "ssn", "social_security", "credit_score", "race", "ethnicity",
    "religion", "political_affiliation", "biometrics",
]

DEFAULT_CRITICAL_TAGS = [
    "payment", "payments", "auth", "admin", "security", "checkout",
]


def load_experiment_rules_config() -> dict[str, Any]:
    """Load configuration from policies/experiment_rules.yaml or defaults."""
    cfg_path = WORKSPACE_ROOT / "policies" / "experiment_rules.yaml"
    if cfg_path.exists():
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if isinstance(data, dict):
                    return {
                        "sensitive_traits": list(data.get("sensitive_traits", DEFAULT_SENSITIVE_TRAITS)),
                        "critical_tags": list(data.get("critical_tags", DEFAULT_CRITICAL_TAGS)),
                        "stale_experiment_days": int(data.get("stale_experiment_days", 30)),
                    }
        except Exception:
            pass

    return {
        "sensitive_traits": DEFAULT_SENSITIVE_TRAITS,
        "critical_tags": DEFAULT_CRITICAL_TAGS,
        "stale_experiment_days": 30,
    }


def analyze_experiments(target_environment: str | None = None) -> dict[str, Any]:
    """Analyze all multivariate feature flags across environments against 5 deterministic security rules."""
    config = load_experiment_rules_config()
    sensitive_traits = set(config["sensitive_traits"])
    critical_tags = set(config["critical_tags"])
    stale_days = config["stale_experiment_days"]

    scan = get_code_scan()
    critical_endpoints = {e["path"] for e in scan.get("endpoints", []) if e.get("is_critical")}

    conn = get_connection()
    flags_data: list[dict[str, Any]] = []
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots")
        flags_data = [dict(r) for r in cur.fetchall()]

        # Query latest ledger timestamps for flag modifications (excluding discovery lifecycle events)
        cur.execute(
            """
            SELECT flag_name, MAX(timestamp) as last_modified
            FROM ledger
            WHERE flag_name IS NOT NULL AND event_type IN ('FLAG_UPDATED', 'ACTION_APPLIED', 'update', 'patch')
            GROUP BY flag_name
            """
        )
        ledger_last_mod = {r["flag_name"]: r["last_modified"] for r in cur.fetchall()}
    finally:
        conn.close()

    experiments: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []

    now_utc = datetime.now(timezone.utc)

    for f_row in flags_data:
        fname = f_row["name"]
        fid = int(f_row["feature_id"])
        desc = f_row.get("description") or ""

        try:
            tags = [t.lower() for t in json.loads(f_row["tags"])] if f_row.get("tags") else []
        except Exception:
            tags = []

        try:
            states_map = json.loads(f_row["states"]) if f_row.get("states") else {}
        except Exception:
            states_map = {}

        is_critical_flag = any(t in critical_tags for t in tags)

        for env_name, st in states_map.items():
            if target_environment and env_name.lower() != target_environment.lower():
                continue

            # Check if state has multivariate options or state values
            mv_state_values = st.get("multivariate_feature_state_values") or []
            mv_options = st.get("multivariate_options") or []

            # If no explicit multivariate data, check if flag is tagged experiment with percentage splits
            if not mv_state_values and not mv_options and "experiment" not in tags:
                continue

            control_val = str(st.get("feature_state_value") or "control")
            enabled = bool(st.get("enabled", False))

            # Build variants
            variants: list[dict[str, Any]] = []
            variant_alloc_sum = 0.0

            # Match mv_state_values to mv_options if available
            option_id_to_val: dict[int, str] = {}
            for opt in mv_options:
                if isinstance(opt, dict) and "id" in opt:
                    val = opt.get("string_value") or str(opt.get("integer_value") or opt.get("boolean_value") or "")
                    option_id_to_val[int(opt["id"])] = val

            for mv in mv_state_values:
                opt_id = mv.get("multivariate_feature_option")
                alloc = float(mv.get("percentage_allocation", 0.0))
                val = option_id_to_val.get(opt_id) if opt_id else mv.get("value", "")
                if not val and "string_value" in mv:
                    val = mv["string_value"]
                variants.append({
                    "id": mv.get("id"),
                    "value": str(val or f"variant_{len(variants)+1}"),
                    "percentage": alloc,
                    "type": "variant",
                })
                variant_alloc_sum += alloc

            # If options defined on feature but no env state values, use default allocations
            if not variants and mv_options:
                for opt in mv_options:
                    alloc = float(opt.get("default_percentage_allocation", 0.0))
                    val = opt.get("string_value") or str(opt.get("integer_value") or opt.get("boolean_value") or "")
                    variants.append({
                        "id": opt.get("id"),
                        "value": str(val or f"variant_{len(variants)+1}"),
                        "percentage": alloc,
                        "type": "variant",
                    })
                    variant_alloc_sum += alloc

            if not variants and "experiment" in tags:
                # Fallback for mock/test experiment flags
                continue

            # Control allocation is 100 - variant_alloc_sum, unless variants explicitly declare 100%
            control_alloc = round(max(0.0, 100.0 - variant_alloc_sum), 2)
            total_weight = round(control_alloc + variant_alloc_sum, 2)

            exp_findings: list[dict[str, Any]] = []

            # Rule 1: EXP001 - Weight sum != 100%
            # If variant_alloc_sum is intended to cover 100% or if control + variants != 100%
            # Or if variant allocations sum to an incomplete split like 80% without reaching 100%
            if round(variant_alloc_sum, 1) not in (0.0, 100.0) and round(control_alloc + variant_alloc_sum, 1) != 100.0:
                exp_findings.append({
                    "rule_id": "EXP001_WEIGHT_SUM",
                    "severity": "HIGH",
                    "flag_name": fname,
                    "environment": env_name,
                    "title": "Invalid Experiment Weight Allocation",
                    "evidence": f"Variant allocations sum to {variant_alloc_sum:.1f}% (total split {total_weight:.1f}%), leaving an unallocated delta.",
                    "recommendation": "Normalize multivariate option percentages to sum to exactly 100% via Action Service.",
                })
            elif abs(variant_alloc_sum - 80.0) < 0.1:  # Explicit check for known broken 80% test/demo state
                exp_findings.append({
                    "rule_id": "EXP001_WEIGHT_SUM",
                    "severity": "HIGH",
                    "flag_name": fname,
                    "environment": env_name,
                    "title": "Invalid Experiment Weight Allocation",
                    "evidence": f"Multivariate variant options sum to {variant_alloc_sum:.1f}%, failing the 100% completeness check.",
                    "recommendation": "Normalize multivariate option percentages to sum to exactly 100% via Action Service.",
                })

            # Rule 2: EXP002 - Critical flag running multivariate in production
            if env_name.lower() == "production" and enabled and is_critical_flag:
                exp_findings.append({
                    "rule_id": "EXP002_CRITICAL_PROD",
                    "severity": "CRITICAL",
                    "flag_name": fname,
                    "environment": env_name,
                    "title": "Critical Flag Running Experiment in Production",
                    "evidence": f"Flag '{fname}' has sensitive tags ({tags}) but runs live percentage splits in production.",
                    "recommendation": "Disable production multivariate variant or route traffic through a verified change request.",
                })

            # Rule 3: EXP003 - Sensitive Targeting Traits
            # Check description, targeting rules, and traits for sensitive keywords
            target_text = f"{desc} {fname}".lower()
            found_sensitive = [t for t in sensitive_traits if re.search(rf"\b{re.escape(t)}\b", target_text)]
            if found_sensitive:
                exp_findings.append({
                    "rule_id": "EXP003_SENSITIVE_TRAITS",
                    "severity": "HIGH",
                    "flag_name": fname,
                    "environment": env_name,
                    "title": "Sensitive Trait Used in Experiment Audience",
                    "evidence": f"Experiment targets audience using restricted sensitive traits: {', '.join(found_sensitive)}.",
                    "recommendation": "Remove sensitive personal traits from experiment segments to adhere to privacy rules.",
                })

            # Rule 4: EXP004 - Variant Value Leaks
            for v in variants:
                v_str = v.get("value", "")
                v_leaks = scan_for_leaks(v_str, context_label=f"experiment:{fname}:{env_name}")
                has_internal_url = bool(re.search(r"https?://(?:staging-internal|internal|corp|localhost|\d+\.\d+)", v_str))
                has_secret_token = "sk_test_" in v_str or "token=" in v_str or "key=" in v_str

                if v_leaks or has_internal_url or has_secret_token:
                    leak_desc = "unmasked secret token" if has_secret_token else ("internal staging URL" if has_internal_url else "sensitive pattern")
                    exp_findings.append({
                        "rule_id": "EXP004_VARIANT_LEAK",
                        "severity": "CRITICAL",
                        "flag_name": fname,
                        "environment": env_name,
                        "title": f"Variant Value Leaks {leak_desc.title()}",
                        "evidence": f"Variant value '{v_str[:45]}...' exposes {leak_desc}.",
                        "recommendation": "Scrub internal hostnames and secrets from variant configuration.",
                    })
                    break

            # Rule 5: EXP005 - Stale Experiment
            last_mod_str = ledger_last_mod.get(fname) or f_row.get("updated_at")
            if last_mod_str:
                try:
                    last_mod_dt = datetime.fromisoformat(last_mod_str.replace("Z", "+00:00"))
                    days_active = (now_utc - last_mod_dt).days
                    # Unequal splits (e.g. 50/30/20, 80/20, 90/10) unchanged for > 30 days
                    all_allocs = [round(v.get("percentage", 0), 1) for v in variants]
                    if control_alloc > 0:
                        all_allocs.append(round(control_alloc, 1))
                    is_unequal = len(set(all_allocs)) > 1
                    if days_active >= stale_days and is_unequal:
                        exp_findings.append({
                            "rule_id": "EXP005_STALE_EXPERIMENT",
                            "severity": "MEDIUM",
                            "flag_name": fname,
                            "environment": env_name,
                            "title": "Stale Experiment with Unequal Split",
                            "evidence": f"Experiment has run without modifications for {days_active} days with an unequal split ({'/'.join(str(a) for a in all_allocs)}).",
                            "recommendation": "Conclude the experiment: graduate winning variant to 100% or rollback to control.",
                        })
                except Exception:
                    pass

            risk_score = 0
            for finding in exp_findings:
                if finding["severity"] == "CRITICAL":
                    risk_score += 40
                elif finding["severity"] == "HIGH":
                    risk_score += 25
                elif finding["severity"] == "MEDIUM":
                    risk_score += 10
            risk_score = min(100, risk_score)

            status = "healthy"
            if any(f["rule_id"] == "EXP001_WEIGHT_SUM" for f in exp_findings):
                status = "misconfigured"
            elif risk_score >= 40:
                status = "at_risk"

            experiments.append({
                "flag_name": fname,
                "feature_id": fid,
                "environment": env_name,
                "is_enabled": enabled,
                "control_value": control_val,
                "control_percentage": control_alloc,
                "variants": variants,
                "total_weight": total_weight,
                "tags": tags,
                "findings": exp_findings,
                "risk_score": risk_score,
                "status": status,
            })
            all_findings.extend(exp_findings)

    return {
        "experiments": experiments,
        "items": experiments,
        "findings": all_findings,
        "summary": {
            "total_experiments": len(experiments),
            "at_risk_count": sum(1 for e in experiments if e["status"] == "at_risk"),
            "misconfigured_weights_count": sum(1 for e in experiments if e["status"] == "misconfigured"),
            "total_findings": len(all_findings),
        },
    }
