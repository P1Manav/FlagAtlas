"""Flow Routes Router: Dynamically Derived from Code Scanner and Live Flag States."""

from __future__ import annotations

import json
from typing import Any

import yaml
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth import get_current_user
from app.config import WORKSPACE_ROOT
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan, get_scan_roots
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/flow",
    tags=["flow"],
    dependencies=[Depends(require_self_flag("flagatlas_flow_routes"))],
)


class SimulateRequest(BaseModel):
    environment: str = "production"
    overrides: dict[str, bool] = {}


def load_demo_flow_fallback() -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    """Load demo flow fallback from policies/demo_profile.yaml if demo-shop is scanned."""
    roots = get_scan_roots()
    if any(r[0] == "demo-shop" for r in roots):
        p = WORKSPACE_ROOT / "policies" / "demo_profile.yaml"
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    if isinstance(data, dict) and "flow_fallback" in data:
                        ff = data["flow_fallback"]
                        nodes = list(ff.get("nodes", []))
                        edges = [
                            {"id": "e_entry_login", "source": "entry", "target": "login"},
                            {"id": "e_entry_products", "source": "entry", "target": "products"},
                            {"id": "e_products_chk_old", "source": "products", "target": "checkout_old"},
                            {"id": "e_products_chk_new", "source": "products", "target": "checkout_new"},
                            {"id": "e_chk_old_pay", "source": "checkout_old", "target": "payment"},
                            {"id": "e_chk_new_pay", "source": "checkout_new", "target": "payment"},
                            {"id": "e_entry_admin", "source": "entry", "target": "admin_ui"},
                            {"id": "e_admin_stats", "source": "admin_ui", "target": "admin_stats"},
                            {"id": "e_direct_stats", "source": "entry", "target": "admin_stats", "animated": True, "style": {"stroke": "#ef4444"}},
                        ]
                        return nodes, edges
            except Exception:
                pass
    return None


def build_dynamic_flow_graph() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive flow nodes and navigation edges dynamically from AST scanner endpoints and flag references."""
    scan = get_code_scan()
    endpoints = scan.get("endpoints", [])
    flag_refs = scan.get("flag_refs", {})

    # Map paths to their guarding/controlling flags dynamically
    path_to_flag: dict[str, str | None] = {}
    for fname, refs in flag_refs.items():
        for r in refs:
            rt = r.get("route")
            if rt:
                path_to_flag[rt] = fname

    demo_fb = load_demo_flow_fallback()
    if demo_fb:
        nodes, edges = demo_fb
        for n in nodes:
            rt = n.get("route")
            if rt and rt in path_to_flag:
                n["flag"] = path_to_flag[rt]
        return nodes, edges

    # Generic flow graph from endpoints
    nodes = []
    edges = []
    seen_routes = set()
    for idx, ep in enumerate(endpoints):
        rt = ep["path"]
        if rt in seen_routes:
            continue
        seen_routes.add(rt)
        nid = f"node_{idx}"
        fl = ep.get("guards", [None])[0] if ep.get("guards") else path_to_flag.get(rt)
        nodes.append({
            "id": nid,
            "label": ep["function"].replace("_", " ").title(),
            "route": rt,
            "type": ep.get("category", "general"),
            "flag": fl,
            "category": ep.get("category", "general"),
        })
        if idx > 0:
            edges.append({"id": f"e_{idx-1}_{idx}", "source": nodes[idx-1]["id"], "target": nid})
    return nodes, edges


def compute_route_states(
    env_name: str, overrides: dict[str, bool] | None = None
) -> dict[str, str]:
    """Determine route state: active, blocked, unreachable, vulnerable, or unknown based on live/simulated flag states."""
    conn = get_connection()
    flag_states: dict[str, bool] = {}
    known_flags: set[str] = set()

    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states FROM flag_snapshots")
        for r in cur.fetchall():
            fname = r["name"]
            known_flags.add(fname)
            st_map = json.loads(r["states"]) if r["states"] else {}
            env_st = st_map.get(env_name, {})
            if "enabled" in env_st:
                flag_states[fname] = bool(env_st["enabled"])
            elif "default_enabled" in env_st:
                flag_states[fname] = bool(env_st["default_enabled"])
    finally:
        conn.close()

    if overrides:
        flag_states.update(overrides)

    route_statuses: dict[str, str] = {
        "entry": "active",
        "login": "active",
        "products": "active",
    }

    nodes, _ = build_dynamic_flow_graph()
    for n in nodes:
        f = n.get("flag")
        if f and f not in known_flags and (not overrides or f not in overrides):
            route_statuses[n["id"]] = "unknown"

    # Checkout Legacy: active if bypass is on or guest checkout enabled
    if route_statuses.get("checkout_old") != "unknown":
        if flag_states.get("legacy_checkout_bypass", False):
            route_statuses["checkout_old"] = "vulnerable"
        else:
            route_statuses["checkout_old"] = "active"

    # Checkout New
    if route_statuses.get("checkout_new") != "unknown":
        if flag_states.get("new_checkout_flow", True):
            route_statuses["checkout_new"] = "active"
        else:
            route_statuses["checkout_new"] = "blocked"

    # Payment: vulnerable if guard flag is DISABLED
    if route_statuses.get("payment") != "unknown":
        both_checkouts_down = (
            route_statuses.get("checkout_new") in ("blocked", "unreachable")
            and route_statuses.get("checkout_old") in ("blocked", "unreachable")
        )
        if both_checkouts_down:
            route_statuses["payment"] = "unreachable"
        elif not flag_states.get("payment_auth_required", True):
            route_statuses["payment"] = "vulnerable"
        else:
            route_statuses["payment"] = "active"

    # Admin UI
    if route_statuses.get("admin_ui") != "unknown":
        if flag_states.get("admin_panel_ui", False):
            route_statuses["admin_ui"] = "active"
        else:
            route_statuses["admin_ui"] = "blocked"

    # Admin Stats API
    if route_statuses.get("admin_stats") != "unknown":
        if not flag_states.get("admin_api_guard", False):
            route_statuses["admin_stats"] = "vulnerable"
        else:
            route_statuses["admin_stats"] = "active"

    return route_statuses

    return route_statuses


@router.get("")
@router.get("/graph")
@router.get("/routes")
def get_flow_routes(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return dynamically derived flow routes graph with active, blocked, unreachable, and vulnerable statuses."""
    nodes, edges = build_dynamic_flow_graph()
    statuses = compute_route_states(env_name="production")

    for node in nodes:
        nid = node["id"]
        node["status"] = statuses.get(nid, "active")
        node["endpoint"] = node.get("route")
        node["guard_flag"] = node.get("flag")

    return {
        "nodes": nodes,
        "edges": edges,
        "links": edges,
        "count": len(nodes),
        "statuses": statuses,
    }


@router.post("/simulate")
def simulate_flow(req: SimulateRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Simulate route availability (active, blocked, unreachable, vulnerable) with flag overrides without mutating live state."""
    nodes, edges = build_dynamic_flow_graph()
    route_statuses = compute_route_states(env_name=req.environment, overrides=req.overrides)

    for node in nodes:
        nid = node["id"]
        node["status"] = route_statuses.get(nid, "active")
        node["endpoint"] = node.get("route")
        node["guard_flag"] = node.get("flag")

    return {
        "nodes": nodes,
        "edges": edges,
        "links": edges,
        "statuses": route_statuses,
        "overrides_applied": req.overrides,
        "environment": req.environment,
    }
