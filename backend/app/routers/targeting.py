"""Sensitive Targeting and Dynamic Audience Breakdown Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.leak_radar import sanitize_data
from app.analyzers.targeting_analyzer import analyze_segment_targeting
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/targeting",
    tags=["targeting"],
    dependencies=[Depends(require_self_flag("flagatlas_targeting_check"))],
)
admin_client = FlagsmithAdminClient()

SEEDED_SEGMENTS = [
    {
        "id": 1,
        "name": "Sensitive Medical & Income Targeting",
        "description": "Targets users based on confidential health indicators and salary range",
        "rules": [
            {
                "type": "ALL",
                "conditions": [
                    {"property": "medical_condition", "operator": "EQUAL", "value": "restricted"},
                    {"property": "income_bracket", "operator": "GREATER_THAN", "value": "100000"},
                ],
            }
        ],
        "environments": ["development", "production"],
        "flag_overrides": ["experimental_health_discount"],
    },
    {
        "id": 2,
        "name": "VIP Premium Tier Split",
        "description": "Targets percentage split of tier=vip accounts",
        "rules": [
            {
                "type": "ALL",
                "conditions": [
                    {"property": "tier", "operator": "EQUAL", "value": "vip"},
                    {"property": "percentage_split", "operator": "PERCENTAGE_SPLIT", "value": "25"},
                ],
            }
        ],
        "environments": ["production"],
        "flag_overrides": ["priority_checkout_pipeline"],
    },
]


@router.get("")
def get_targeting_analysis(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Audit segments for sensitive trait rules and provide dynamically evaluated audience breakdown."""
    segments = list(SEEDED_SEGMENTS)
    identities: list[dict[str, Any]] = []

    # Attempt to query live segments and identities from Flagsmith
    try:
        projs = admin_client.get_projects()
        if projs:
            live_segs = admin_client.get_segments(int(projs[0]["id"]))
            if live_segs:
                segments = live_segs

        # Query identities from development/staging environment
        envs = admin_client.get_environments(int(projs[0]["id"])) if projs else []
        for e in envs:
            if e.get("api_key"):
                ids = admin_client.get_identities(e["api_key"])
                if ids:
                    identities.extend(ids)
                    break
    except Exception:
        pass

    source_type = "flagsmith" if identities else "none"
    result = analyze_segment_targeting(segments=segments, identities=identities if identities else [], source=source_type)
    result["segments"] = segments
    result["affected_environments"] = ["development", "staging", "production"]
    result["data_source"] = result.get("data_source", "none" if not identities else "flagsmith")
    result["live_identities_count"] = len(identities) if identities else 0
    result["synthetic_identities_count"] = 0
    result["audience_source_label"] = "live Flagsmith identities" if identities else "no identities available"
    # Align UI keys expected by Targeting.tsx
    result["sensitive_traits"] = [
        {
            "trait_key": s.get("property") or s.get("matched_keyword") or s.get("segment_name"),
            "reason": s.get("description", ""),
            "location": f"{s.get('segment_name')} ({s.get('source', 'segment')})",
            "severity": s.get("severity", "high"),
        }
        for s in result.get("sensitive_segments", [])
    ]
    if result.get("segment_membership"):
        result["audience_breakdown"] = [
            *result["segment_membership"],
            *[
                {
                    "segment_name": f"Tier: {a['tier']}",
                    "matched_identities": a["count"],
                    "count": a["count"],
                    "percentage": a["percentage"],
                }
                for a in result.get("audience_breakdown", [])
            ],
        ]
    return sanitize_data(result)
