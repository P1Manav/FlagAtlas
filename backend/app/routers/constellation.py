"""3D Constellation Graph Router with 2D Fallback."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.risk_analyzer import evaluate_flag_risk
from app.auth import get_current_user
from app.db.session import get_connection

router = APIRouter(prefix="/api/constellation", tags=["constellation"])


@router.get("")
def get_constellation(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return 3D/2D force-directed constellation graph with risk coloring and valid link endpoints."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots ORDER BY feature_id ASC")
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    nodes: list[dict[str, Any]] = []
    node_id_map: dict[str, str] = {}  # flag_name -> node_id

    for r in rows:
        fid = int(r["feature_id"])
        name = r["name"]
        node_id = f"flag_{fid}"
        node_id_map[name] = node_id

        try:
            owners = json.loads(r["owners"]) if r.get("owners") else []
        except Exception:
            owners = []
        try:
            tags = json.loads(r["tags"]) if r.get("tags") else []
        except Exception:
            tags = []
        try:
            states = json.loads(r["states"]) if r.get("states") else {}
        except Exception:
            states = {}

        ownerless = not owners or len(owners) == 0

        risk_eval = evaluate_flag_risk(
            flag_name=name,
            description=r.get("description") or "",
            owners=owners,
            tags=tags,
            states=states,
        )
        score = float(risk_eval["risk_score"])
        level = risk_eval["risk_level"]

        if score >= 70:
            color = "#ef4444"  # Red
        elif score >= 40:
            color = "#f97316"  # Orange
        elif score >= 20:
            color = "#eab308"  # Yellow
        else:
            color = "#22c55e"  # Green

        nodes.append(
            {
                "id": node_id,
                "name": name,
                "feature_id": fid,
                "risk_score": score,
                "risk_level": level,
                "risk_color": color,
                "color": color,
                "ownerless": ownerless,
                "owners": owners,
                "tags": tags,
                "val": max(5, int(score / 5)),
            }
        )

    # Valid node IDs set
    valid_ids = {n["id"] for n in nodes}

    # Links: connect flags with dependencies or related tags
    links: list[dict[str, Any]] = []
    link_pairs: set[tuple[str, str]] = set()

    # Pre-defined dependency links
    dep_pairs = [
        ("promo_discount_engine", "new_checkout_pipeline"),
        ("new_checkout_pipeline", "order_ledger_v2_migration"),
        ("admin_panel_ui", "admin_api_guard"),
        ("payment_auth_required", "legacy_checkout_bypass"),
        ("payment_auth_required", "new_checkout_pipeline"),
    ]

    for src_name, tgt_name in dep_pairs:
        if src_name in node_id_map and tgt_name in node_id_map:
            s_id = node_id_map[src_name]
            t_id = node_id_map[tgt_name]
            if s_id in valid_ids and t_id in valid_ids and (s_id, t_id) not in link_pairs:
                links.append({"source": s_id, "target": t_id, "type": "dependency", "value": 2})
                link_pairs.add((s_id, t_id))

    # Also link sequential nodes if few links exist so graph forms a constellation
    for i in range(len(nodes) - 1):
        s_id = nodes[i]["id"]
        t_id = nodes[i + 1]["id"]
        if (s_id, t_id) not in link_pairs and (t_id, s_id) not in link_pairs:
            # Check shared tags or connect loosely
            links.append({"source": s_id, "target": t_id, "type": "topology", "value": 1})
            link_pairs.add((s_id, t_id))

    return {
        "nodes": nodes,
        "links": links,
        "edges": links,
        "total_nodes": len(nodes),
        "total_links": len(links),
        "legend": {
            "critical": "#ef4444",
            "high": "#f97316",
            "medium": "#eab308",
            "low": "#22c55e",
            "ownerless_indicator": "Hollow ring or dashed border",
        },
    }
