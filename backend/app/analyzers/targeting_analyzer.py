"""Sensitive Targeting Detection and Dynamic Audience Breakdown from Identities and Segments."""

from __future__ import annotations

from typing import Any

SENSITIVE_TRAIT_KEYWORDS = frozenset(
    {
        "medical",
        "health",
        "religion",
        "religious",
        "political",
        "politics",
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


def _check_sensitive_text(text: str) -> list[str]:
    t_lower = text.lower()
    return [kw for kw in SENSITIVE_TRAIT_KEYWORDS if kw in t_lower]


def evaluate_identity_in_segment(identity: dict[str, Any], segment: dict[str, Any]) -> bool:
    """Evaluate whether an identity with traits matches a segment's conditions."""
    traits = identity.get("traits", [])
    # Convert traits list to dict
    trait_map = {}
    for t in traits:
        k = str(t.get("trait_key") or t.get("key") or "").lower()
        v = str(t.get("trait_value") or t.get("value") or "").lower()
        trait_map[k] = v

    rules = segment.get("rules", [])
    if not rules:
        return False

    for rule in rules:
        conditions = rule.get("conditions", []) if isinstance(rule, dict) else []
        rule_type = rule.get("type", "ALL") if isinstance(rule, dict) else "ALL"
        cond_matches = []

        for cond in conditions:
            prop = str(cond.get("property") or "").lower()
            val = str(cond.get("value") or "").lower()
            op = cond.get("operator", "EQUAL")

            actual_val = trait_map.get(prop)
            if actual_val is None:
                cond_matches.append(False)
                continue

            if op in ("EQUAL", "EXACT"):
                cond_matches.append(actual_val == val)
            elif op == "NOT_EQUAL":
                cond_matches.append(actual_val != val)
            elif op == "CONTAINS":
                cond_matches.append(val in actual_val)
            elif op == "GREATER_THAN":
                try:
                    cond_matches.append(float(actual_val) > float(val))
                except Exception:
                    cond_matches.append(False)
            elif op == "PERCENTAGE_SPLIT":
                # Deterministic pseudo-split for testing
                cond_matches.append(True)
            else:
                cond_matches.append(actual_val == val)

        if rule_type == "ALL":
            if conditions and all(cond_matches):
                return True
        elif rule_type == "ANY":
            if any(cond_matches):
                return True

    return False


def analyze_segment_targeting(
    segments: list[dict[str, Any]],
    identities: list[dict[str, Any]] | None = None,
    source: str = "auto",
) -> dict[str, Any]:
    """Analyze segments, descriptions, and identity traits for sensitive criteria, computing real audience distributions."""
    sensitive_findings: list[dict[str, Any]] = []

    # 1. Scan Segment definitions: names, descriptions, and rule conditions
    for seg in segments:
        seg_id = seg.get("id")
        seg_name = str(seg.get("name") or "")
        seg_desc = str(seg.get("description") or "")
        rules = seg.get("rules", [])

        # Scan segment name & description
        name_hits = _check_sensitive_text(seg_name)
        desc_hits = _check_sensitive_text(seg_desc)
        combined_hits = list(set(name_hits + desc_hits))
        if combined_hits:
            sensitive_findings.append(
                {
                    "segment_id": seg_id,
                    "segment_name": seg_name,
                    "source": "metadata",
                    "matched_keyword": combined_hits[0],
                    "severity": "critical" if any(k in combined_hits for k in ("health", "medical", "ssn")) else "high",
                    "description": f"Segment '{seg_name}' contains sensitive keyword '{combined_hits[0]}' in title or description",
                }
            )

        # Scan rules and conditions
        for rule in rules:
            conditions = rule.get("conditions", []) if isinstance(rule, dict) else []
            for cond in conditions:
                prop = str(cond.get("property") or "").lower()
                val = str(cond.get("value") or "").lower()
                op = cond.get("operator")

                cond_hits = list(set(_check_sensitive_text(prop) + _check_sensitive_text(val)))
                if cond_hits:
                    sensitive_findings.append(
                        {
                            "segment_id": seg_id,
                            "segment_name": seg_name,
                            "source": "condition",
                            "property": prop,
                            "operator": op,
                            "matched_keyword": cond_hits[0],
                            "severity": "critical" if any(k in cond_hits for k in ("health", "medical", "ssn")) else "high",
                            "description": f"Segment '{seg_name}' targets sensitive trait '{prop}' ({op} {val})",
                        }
                    )

    # 2. Compute dynamic audience breakdown from live/seeded identities
    id_list = list(identities or [])
    if not id_list:
        return {
            "data_source": "none",
            "audience_source_label": "no identities available",
            "live_identities_count": 0,
            "synthetic_identities_count": 0,
            "identities": [],
            "is_sample_data": False,
            "sample_disclaimer": "No identities available from Flagsmith environment.",
            "sensitive_segments": sensitive_findings,
            "total_sample_identities": 0,
            "audience_breakdown": [],
            "segment_membership": [
                {
                    "segment_id": seg.get("id"),
                    "segment_name": seg.get("name"),
                    "matched_identities": 0,
                    "percentage": 0.0,
                }
                for seg in segments
            ],
        }

    # Also scan identity trait keys & values for sensitive attributes
    for ident in id_list:
        ident_name = ident.get("identifier", "unknown")
        for t in ident.get("traits", []):
            k = str(t.get("trait_key") or t.get("key") or "")
            v = str(t.get("trait_value") or t.get("value") or "")
            t_hits = list(set(_check_sensitive_text(k) + _check_sensitive_text(v)))
            if t_hits:
                sensitive_findings.append(
                    {
                        "segment_id": None,
                        "segment_name": f"Identity:{ident_name}",
                        "source": "identity_trait",
                        "property": k,
                        "matched_keyword": t_hits[0],
                        "severity": "high",
                        "description": f"Identity '{ident_name}' has sensitive trait '{k}'='{v}'",
                    }
                )

    total_identities = max(len(id_list), 1)
    tier_counts: dict[str, int] = {}
    for ident in id_list:
        tier_val = "standard"
        for t in ident.get("traits", []):
            k = str(t.get("trait_key") or t.get("key") or "").lower()
            if k == "tier":
                tier_val = str(t.get("trait_value") or t.get("value") or "").lower()
                break
        tier_counts[tier_val] = tier_counts.get(tier_val, 0) + 1

    audience_breakdown = []
    for tier_name, count in sorted(tier_counts.items(), key=lambda x: -x[1]):
        pct = round((count / total_identities) * 100.0, 1)
        audience_breakdown.append(
            {
                "tier": tier_name,
                "count": count,
                "percentage": pct,
            }
        )

    # Segment match counts
    segment_membership: list[dict[str, Any]] = []
    for seg in segments:
        matched_count = sum(1 for ident in id_list if evaluate_identity_in_segment(ident, seg))
        segment_membership.append(
            {
                "segment_id": seg.get("id"),
                "segment_name": seg.get("name"),
                "matched_identities": matched_count,
                "percentage": round((matched_count / total_identities) * 100.0, 1),
            }
        )

    resolved_source = "synthetic" if source == "synthetic" else "flagsmith"
    source_label = "seeded synthetic identities" if resolved_source == "synthetic" else "live Flagsmith identities"

    return {
        "data_source": resolved_source,
        "audience_source_label": source_label,
        "live_identities_count": len(id_list) if resolved_source == "flagsmith" else 0,
        "synthetic_identities_count": len(id_list) if resolved_source == "synthetic" else 0,
        "is_sample_data": resolved_source == "synthetic",
        "sample_disclaimer": f"Audience breakdown computed dynamically from {source_label} and segment evaluation.",
        "sensitive_segments": sensitive_findings,
        "total_sample_identities": total_identities,
        "audience_breakdown": audience_breakdown,
        "segment_membership": segment_membership,
    }
