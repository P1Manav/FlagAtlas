"""Constellation Map Graph Router: Derived Strictly from Real Relations (Dependencies, Shared Files/Endpoints, and Tags)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.risk_analyzer import evaluate_flag_risk
from app.auth import get_current_user
from app.db.session import get_connection
from app.policy.engine import load_policy_config
from app.scanner.code_scanner import get_code_scan
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/constellation",
    tags=["constellation"],
    dependencies=[Depends(require_self_flag("flagatlas_constellation_3d"))],
)


@router.get("")
def get_constellation(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return 2D force-directed constellation graph with risk coloring and real evidence-based relations only."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots ORDER BY feature_id ASC")
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})
    policy_cfg = load_policy_config()

    nodes: list[dict[str, Any]] = []
    node_id_map: dict[str, str] = {}  # flag_name -> node_id
    flag_tags_map: dict[str, set[str]] = {}
    flag_routes_map: dict[str, set[str]] = {}
    flag_files_map: dict[str, set[str]] = {}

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
        tag_set = set(str(t.get("label") if isinstance(t, dict) else t).lower() for t in tags)
        flag_tags_map[name] = tag_set

        # Collect code routes and files for this flag
        refs = flag_refs.get(name, [])
        routes = {ref["route"] for ref in refs if ref.get("route")}
        files = {ref["file"] for ref in refs if ref.get("file")}
        flag_routes_map[name] = routes
        flag_files_map[name] = files

        risk_eval = evaluate_flag_risk(
            flag_name=name,
            description=r.get("description") or "",
            owners=owners,
            tags=tags,
            states=states,
            code_refs=refs,
        )
        score = float(risk_eval["risk_score"])
        level = risk_eval["risk_level"]

        if score >= 70:
            color = "#ef4444"  # Red (Critical)
        elif score >= 40:
            color = "#f97316"  # Orange (High)
        elif score >= 20:
            color = "#eab308"  # Yellow (Medium)
        else:
            color = "#22c55e"  # Green (Low)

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

    valid_ids = {n["id"] for n in nodes}
    links: list[dict[str, Any]] = []
    link_pairs: set[tuple[str, str]] = set()

    def add_link(src: str, tgt: str, link_type: str, weight: int) -> None:
        if src in node_id_map and tgt in node_id_map:
            s_id = node_id_map[src]
            t_id = node_id_map[tgt]
            if s_id != t_id and s_id in valid_ids and t_id in valid_ids:
                pair = tuple(sorted((s_id, t_id)))
                if pair not in link_pairs:
                    links.append({
                        "source": s_id,
                        "target": t_id,
                        "type": link_type,
                        "value": weight,
                    })
                    link_pairs.add(pair)

    # 1. Real Relation: Policy "requires" rules (B needs A)
    for rule in policy_cfg.get("rules", []):
        if rule.get("rule_type") in ("requires_flag", "invalid_state"):
            f1 = rule.get("flag")
            f2 = rule.get("requires")
            if f1 and f2:
                add_link(f1, f2, "policy_dependency", 3)

    # 2. Real Relation: Shared endpoints and code files in scanner
    all_flag_names = list(node_id_map.keys())
    for i in range(len(all_flag_names)):
        f1 = all_flag_names[i]
        for j in range(i + 1, len(all_flag_names)):
            f2 = all_flag_names[j]

            # Shared routes (e.g. both guard or are evaluated in /payment or /admin)
            shared_routes = flag_routes_map.get(f1, set()) & flag_routes_map.get(f2, set())
            if shared_routes:
                add_link(f1, f2, "shared_endpoint", 2)
                continue

            # Shared functional tags (e.g. payments, migration, ui)
            shared_tags = flag_tags_map.get(f1, set()) & flag_tags_map.get(f2, set())
            if shared_tags:
                add_link(f1, f2, "shared_tag", 1)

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
            "link_types": ["policy_dependency", "shared_endpoint", "shared_tag"],
            "ownerless_indicator": "Hollow ring or dashed border",
        },
    }
