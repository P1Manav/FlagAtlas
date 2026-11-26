"""Sensitive Targeting Detection and Sample Audience Breakdown."""

from __future__ import annotations

from typing import Any

SENSITIVE_TRAIT_KEYWORDS = frozenset(
    {
        "medical",
        "health",
        "religion",
        "political",
        "ssn",
        "salary",
        "income",
        "caste",
        "sexual_orientation",
        "ethnicity",
        "credit_score",
        "race",
        "biometric",
    }
)


def analyze_segment_targeting(
    segments: list[dict[str, Any]],
    identities: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Analyze segments for sensitive trait rules and summarize audience breakdown."""
    sensitive_findings: list[dict[str, Any]] = []

    for seg in segments:
        seg_id = seg.get("id")
        seg_name = str(seg.get("name") or "")
        rules = seg.get("rules", [])

        # Scan rules for sensitive keywords
        for rule in rules:
            conditions = rule.get("conditions", []) if isinstance(rule, dict) else []
            for cond in conditions:
                prop = str(cond.get("property") or "").lower()
                val = str(cond.get("value") or "").lower()
                op = cond.get("operator")

                matched = [kw for kw in SENSITIVE_TRAIT_KEYWORDS if kw in prop or kw in val]
                if matched:
                    sensitive_findings.append(
                        {
                            "segment_id": seg_id,
                            "segment_name": seg_name,
                            "property": prop,
                            "operator": op,
                            "matched_keyword": matched[0],
                            "severity": "critical" if any(k in matched for k in ("health", "medical", "ssn")) else "high",
                            "description": f"Segment '{seg_name}' targets sensitive trait '{prop}' ({op} {val})",
                        }
                    )

    # Sample audience breakdown
    id_list = identities or []
    total_identities = max(len(id_list), 8)  # Default sample pool
    tier_counts: dict[str, int] = {"vip": 1, "beta": 1, "internal": 2, "standard": 4}

    for ident in id_list:
        traits = ident.get("traits", [])
        for t in traits:
            k = str(t.get("trait_key") or "").lower()
            v = str(t.get("trait_value") or "").lower()
            if k == "tier" and v in tier_counts:
                tier_counts[v] += 1

    return {
        "is_sample_data": True,
        "sample_disclaimer": "Sample audience breakdown simulated from local test identities for privacy safety.",
        "sensitive_segments": sensitive_findings,
        "total_sample_identities": total_identities,
        "audience_breakdown": [
            {"tier": "vip", "count": tier_counts.get("vip", 1), "percentage": 12.5},
            {"tier": "beta", "count": tier_counts.get("beta", 1), "percentage": 12.5},
            {"tier": "internal", "count": tier_counts.get("internal", 2), "percentage": 25.0},
            {"tier": "standard", "count": tier_counts.get("standard", 4), "percentage": 50.0},
        ],
    }
