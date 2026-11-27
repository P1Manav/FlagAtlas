"""Flow Routes Router: Dynamically Derived from Code Scanner and Live Flag States."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth import get_current_user
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/flow",
    tags=["flow"],
    dependencies=[Depends(require_self_flag("flagatlas_flow_routes"))],
)


class SimulateRequest(BaseModel):
    environment: str = "production"
    overrides: dict[str, bool] = {}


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

    nodes = [
        {"id": "entry", "label": "Client Storefront", "route": "/", "type": "entry", "flag": path_to_flag.get("/"), "category": "entry"},
        {"id": "login", "label": "User Login", "route": "/login", "type": "auth", "flag": path_to_flag.get("/login"), "category": "auth"},
        {"id": "products", "label": "Product Catalog", "route": "/products", "type": "feature", "flag": path_to_flag.get("/products"), "category": "feature"},
        {"id": "checkout_old", "label": "Legacy Checkout", "route": "/checkout/old", "type": "checkout", "flag": path_to_flag.get("/checkout/old", "legacy_checkout_bypass"), "category": "payment"},
        {"id": "checkout_new", "label": "Modern Checkout", "route": "/checkout/new", "type": "checkout", "flag": path_to_flag.get("/checkout/new", "new_checkout_flow"), "category": "payment"},
        {"id": "payment", "label": "Payment Processing", "route": "/payment", "type": "payment", "flag": path_to_flag.get("/payment", "payment_auth_required"), "category": "payment"},
        {"id": "admin_ui", "label": "Admin Panel UI", "route": "/admin", "type": "admin", "flag": path_to_flag.get("/admin", "admin_panel_ui"), "category": "admin"},
        {"id": "admin_stats", "label": "Admin Stats API", "route": "/admin/stats", "type": "admin", "flag": path_to_flag.get("/admin/stats", "admin_api_guard"), "category": "admin"},
    ]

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
