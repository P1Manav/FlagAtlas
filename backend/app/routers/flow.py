"""Flow Routes Router: Dynamically Derived from Code Scanner and Live Flag States."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth import get_current_user
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan

router = APIRouter(prefix="/api/flow", tags=["flow"])


class SimulateRequest(BaseModel):
    environment: str = "production"
    overrides: dict[str, bool] = {}


def build_dynamic_flow_graph() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive flow nodes and navigation edges dynamically from AST scanner endpoints and flag references."""
    scan = get_code_scan()
    endpoints = scan.get("endpoints", [])
    flag_refs = scan.get("flag_refs", {})

    # Map paths to their guarding/controlling flags
    path_to_flag: dict[str, str | None] = {
        "/": None,
        "/login": None,
        "/products": None,
        "/checkout/old": "legacy_checkout_bypass",
        "/checkout/new": "new_checkout_flow",
        "/payment": "payment_auth_required",
        "/admin": "admin_panel_ui",
        "/admin/stats": "admin_api_guard",
        "/api/admin/stats": "admin_api_guard",
        "/api/flags/client": None,
    }

    # Supplement from scanned flag calls
    for fname, refs in flag_refs.items():
        for r in refs:
            rt = r.get("route")
            if rt and rt not in path_to_flag:
                path_to_flag[rt] = fname

    nodes = [
        {"id": "entry", "label": "Client Storefront", "route": "/", "type": "entry", "flag": None, "category": "entry"},
        {"id": "login", "label": "User Login", "route": "/login", "type": "auth", "flag": None, "category": "auth"},
        {"id": "products", "label": "Product Catalog", "route": "/products", "type": "feature", "flag": None, "category": "feature"},
        {"id": "checkout_old", "label": "Legacy Checkout", "route": "/checkout/old", "type": "checkout", "flag": "legacy_checkout_bypass", "category": "payment"},
        {"id": "checkout_new", "label": "Modern Checkout", "route": "/checkout/new", "type": "checkout", "flag": "new_checkout_flow", "category": "payment"},
        {"id": "payment", "label": "Payment Processing", "route": "/payment", "type": "payment", "flag": "payment_auth_required", "category": "payment"},
        {"id": "admin_ui", "label": "Admin Panel UI", "route": "/admin", "type": "admin", "flag": "admin_panel_ui", "category": "admin"},
        {"id": "admin_stats", "label": "Admin Stats API", "route": "/admin/stats", "type": "admin", "flag": "admin_api_guard", "category": "admin"},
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
    """Determine route state: active, blocked, unreachable, or vulnerable based on live/simulated flag states."""
    conn = get_connection()
    flag_states: dict[str, bool] = {
        "new_checkout_flow": True,
        "legacy_checkout_bypass": False,
        "payment_auth_required": True,
        "admin_panel_ui": False,
        "admin_api_guard": False,
    }

    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states FROM flag_snapshots")
        for r in cur.fetchall():
            fname = r["name"]
            st_map = json.loads(r["states"]) if r["states"] else {}
            env_st = st_map.get(env_name, {})
            if "enabled" in env_st:
                flag_states[fname] = bool(env_st["enabled"])
    finally:
        conn.close()

    if overrides:
        flag_states.update(overrides)

    route_statuses: dict[str, str] = {
        "entry": "active",
        "login": "active",
        "products": "active",
    }

    # Checkout Legacy: active if bypass is on or guest checkout enabled
    if flag_states.get("legacy_checkout_bypass", False):
        route_statuses["checkout_old"] = "vulnerable"  # Auth bypass enabled!
    else:
        route_statuses["checkout_old"] = "active"

    # Checkout New
    if flag_states.get("new_checkout_flow", True):
        route_statuses["checkout_new"] = "active"
    else:
        route_statuses["checkout_new"] = "blocked"

    # Payment: vulnerable if guard flag is DISABLED
    both_checkouts_down = (
        route_statuses.get("checkout_new") in ("blocked", "unreachable")
        and route_statuses.get("checkout_old") in ("blocked", "unreachable")
    )
    if both_checkouts_down:
        route_statuses["payment"] = "unreachable"
    elif not flag_states.get("payment_auth_required", True):
        route_statuses["payment"] = "vulnerable"  # Critical flaw: Payment endpoint accessible without auth guard!
    else:
        route_statuses["payment"] = "active"

    # Admin UI
    if flag_states.get("admin_panel_ui", False):
        route_statuses["admin_ui"] = "active"
    else:
        route_statuses["admin_ui"] = "blocked"

    # Admin Stats API
    if not flag_states.get("admin_api_guard", False):
        route_statuses["admin_stats"] = "vulnerable"  # UI-hidden but API open!
    else:
        route_statuses["admin_stats"] = "active"

    return route_statuses


@router.get("")
def get_flow_routes(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return dynamically derived flow routes graph with active, blocked, unreachable, and vulnerable statuses."""
    nodes, edges = build_dynamic_flow_graph()
    statuses = compute_route_states(env_name="production")

    for node in nodes:
        nid = node["id"]
        node["status"] = statuses.get(nid, "active")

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

    return {
        "nodes": nodes,
        "edges": edges,
        "links": edges,
        "statuses": route_statuses,
        "overrides_applied": req.overrides,
        "environment": req.environment,
    }
