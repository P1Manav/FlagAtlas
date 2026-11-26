"""Interactive Flow Routes and Simulation Router."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth import get_current_user
from app.db.session import get_connection

router = APIRouter(prefix="/api/flow", tags=["flow"])

FLOW_NODES = [
    {"id": "entry", "label": "Client Entry", "route": "/", "type": "entry", "flag": None},
    {"id": "login", "label": "User Login", "route": "/login", "type": "auth", "flag": None},
    {"id": "products", "label": "Product Catalog", "route": "/products", "type": "feature", "flag": "products_list_enabled"},
    {"id": "product_detail", "label": "Product Detail", "route": "/products/{id}", "type": "feature", "flag": "products_list_enabled"},
    {"id": "checkout_legacy", "label": "Legacy Checkout", "route": "/checkout/legacy", "type": "checkout", "flag": "legacy_checkout_bypass"},
    {"id": "checkout_new", "label": "New Checkout", "route": "/checkout/new", "type": "checkout", "flag": "new_checkout_pipeline"},
    {"id": "payment", "label": "Payment Processing", "route": "/payment", "type": "payment", "flag": "payment_auth_required"},
    {"id": "admin_ui", "label": "Admin Panel UI", "route": "/admin", "type": "admin", "flag": "admin_panel_ui"},
    {"id": "admin_stats", "label": "Admin Stats API", "route": "/admin/stats", "type": "admin", "flag": "admin_api_guard"},
]

FLOW_EDGES = [
    {"id": "e_entry_login", "source": "entry", "target": "login"},
    {"id": "e_entry_products", "source": "entry", "target": "products"},
    {"id": "e_login_products", "source": "login", "target": "products"},
    {"id": "e_products_detail", "source": "products", "target": "product_detail"},
    {"id": "e_products_legacy", "source": "products", "target": "checkout_legacy"},
    {"id": "e_products_new", "source": "products", "target": "checkout_new"},
    {"id": "e_legacy_payment", "source": "checkout_legacy", "target": "payment"},
    {"id": "e_new_payment", "source": "checkout_new", "target": "payment"},
    {"id": "e_login_admin", "source": "login", "target": "admin_ui"},
    {"id": "e_admin_stats", "source": "admin_ui", "target": "admin_stats"},
    {"id": "e_entry_stats", "source": "entry", "target": "admin_stats"},  # Direct API exposure
]


class SimulateRequest(BaseModel):
    overrides: dict[str, Any] = {}


@router.get("/graph")
def get_flow_graph(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return interactive route flow graph nodes and transition edges."""
    return {
        "nodes": FLOW_NODES,
        "edges": FLOW_EDGES,
    }


@router.post("/simulate")
def simulate_flow(req: SimulateRequest, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Simulate route availability (active, blocked, unreachable) with flag overrides without mutating live state."""
    # Read current snapshot state
    conn = get_connection()
    flag_states: dict[str, bool] = {
        "products_list_enabled": True,
        "new_checkout_pipeline": True,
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
            st_raw = r["states"]
            if st_raw:
                try:
                    st_map = json.loads(st_raw)
                    prod_st = st_map.get("production") or st_map.get("development") or {}
                    flag_states[fname] = bool(prod_st.get("enabled", True))
                except Exception:
                    pass
    finally:
        conn.close()

    # Apply simulation overrides (ignoring unknown keys safely)
    for k, v in req.overrides.items():
        flag_states[k] = bool(v)

    # Classify each node status
    route_statuses: dict[str, str] = {}
    node_evaluations: list[dict[str, Any]] = []

    # Entry is always active
    route_statuses["entry"] = "active"

    # Products
    if flag_states.get("products_list_enabled", True):
        route_statuses["products"] = "active"
        route_statuses["product_detail"] = "active"
    else:
        route_statuses["products"] = "blocked"
        route_statuses["product_detail"] = "unreachable"

    # Login
    route_statuses["login"] = "active"

    # Checkout legacy
    if route_statuses.get("products") == "blocked":
        route_statuses["checkout_legacy"] = "unreachable"
    elif flag_states.get("legacy_checkout_bypass", False):
        route_statuses["checkout_legacy"] = "active"
    else:
        route_statuses["checkout_legacy"] = "blocked"

    # Checkout new
    if route_statuses.get("products") == "blocked":
        route_statuses["checkout_new"] = "unreachable"
    elif flag_states.get("new_checkout_pipeline", True):
        route_statuses["checkout_new"] = "active"
    else:
        route_statuses["checkout_new"] = "blocked"

    # Payment
    if route_statuses.get("checkout_new") in ("blocked", "unreachable") and route_statuses.get("checkout_legacy") in ("blocked", "unreachable"):
        route_statuses["payment"] = "unreachable"
    elif flag_states.get("payment_auth_required", True):
        route_statuses["payment"] = "active"
    else:
        route_statuses["payment"] = "active"  # Active but vulnerable / unauthenticated

    # Admin UI
    if flag_states.get("admin_panel_ui", False):
        route_statuses["admin_ui"] = "active"
    else:
        route_statuses["admin_ui"] = "blocked"

    # Admin Stats API
    if flag_states.get("admin_api_guard", False):
        route_statuses["admin_stats"] = "active"
    else:
        # If guard is off, it is open / active
        route_statuses["admin_stats"] = "active"

    for node in FLOW_NODES:
        nid = node["id"]
        st = route_statuses.get(nid, "active")
        node_evaluations.append({**node, "status": st})

    active_count = sum(1 for s in route_statuses.values() if s == "active")
    blocked_count = sum(1 for s in route_statuses.values() if s == "blocked")
    unreachable_count = sum(1 for s in route_statuses.values() if s == "unreachable")

    return {
        "simulated": True,
        "is_simulated": True,
        "overrides_applied": req.overrides,
        "node_statuses": route_statuses,
        "nodes": node_evaluations,
        "summary": {
            "active": active_count,
            "blocked": blocked_count,
            "unreachable": unreachable_count,
        },
    }
