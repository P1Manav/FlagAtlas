"""Sensitive Targeting and Sample Audience Breakdown Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.leak_radar import sanitize_data
from app.analyzers.targeting_analyzer import analyze_segment_targeting
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient

router = APIRouter(prefix="/api/targeting", tags=["targeting"])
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
        "description": "Targets 25% percentage split of tier=vip accounts",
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
    """Audit segments for sensitive trait rules and provide privacy-safe sample audience breakdown."""
    segments = list(SEEDED_SEGMENTS)

    # Attempt to query live segments from Flagsmith
    try:
        projs = admin_client.get_projects()
        if projs:
            live_segs = admin_client.get_segments(int(projs[0]["id"]))
            if live_segs:
                segments.extend(live_segs)
    except Exception:
        pass

    result = analyze_segment_targeting(segments)
    result["segments"] = segments
    result["affected_environments"] = ["development", "staging", "production"]
    return sanitize_data(result)
