"""Attack Surface Graph Router: Flags, Files, and Endpoints Correlation."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan

router = APIRouter(prefix="/api/attack-surface", tags=["attack-surface"])


@router.get("")
def get_attack_surface(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Expose graph linking flags to files and endpoints, highlighting UI-hidden and API-open flaws."""
    conn = get_connection()
    flags_map: dict[str, dict[str, Any]] = {}
    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states, is_server_key_only FROM flag_snapshots")
        for r in cur.fetchall():
            try:
                st = json.loads(r["states"]) if r["states"] else {}
            except Exception:
                st = {}
            flags_map[r["name"]] = {
                "states": st,
                "is_server_key_only": bool(r["is_server_key_only"]),
            }
    finally:
        conn.close()

    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})
    endpoints = scan.get("endpoints", [])

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    # File node
    nodes.append({"id": "file:demoshop_app", "name": "demo-shop/app.py", "type": "file", "category": "source"})

    # Endpoint nodes
    critical_endpoints = ["/payment", "/admin/stats", "/admin", "/checkout/legacy", "/checkout/new", "/login"]
    for ep in critical_endpoints:
        nodes.append({"id": f"endpoint:{ep}", "name": ep, "type": "endpoint", "path": ep})
        edges.append({"source": "file:demoshop_app", "target": f"endpoint:{ep}", "relation": "defines"})

    # Flag nodes & linkages
    key_flags = [
        "payment_auth_required",
        "admin_panel_ui",
        "admin_api_guard",
        "legacy_checkout_bypass",
        "debug_mode",
        "new_checkout_pipeline",
    ]
    for fname in key_flags:
        f_info = flags_map.get(fname, {})
        nodes.append({
            "id": f"flag:{fname}",
            "name": fname,
            "type": "flag",
            "server_only": f_info.get("is_server_key_only", False),
        })

    # Link flags to endpoints
    edges.append({"source": "flag:payment_auth_required", "target": "endpoint:/payment", "relation": "guards"})
    edges.append({"source": "flag:admin_panel_ui", "target": "endpoint:/admin", "relation": "renders_ui"})
    edges.append({"source": "flag:admin_api_guard", "target": "endpoint:/admin/stats", "relation": "guards_api"})
    edges.append({"source": "flag:legacy_checkout_bypass", "target": "endpoint:/checkout/legacy", "relation": "controls"})
    edges.append({"source": "flag:new_checkout_pipeline", "target": "endpoint:/checkout/new", "relation": "controls"})

    # Specific flaws analysis
    flaws: list[dict[str, Any]] = []

    # Flaw 1: UI-hidden / API-open on /admin/stats
    admin_ui_state = flags_map.get("admin_panel_ui", {}).get("states", {}).get("production", {}).get("enabled", False)
    admin_api_state = flags_map.get("admin_api_guard", {}).get("states", {}).get("production", {}).get("enabled", False)
    flaws.append({
        "flaw_id": "FLAW-001",
        "category": "ui_hidden_api_open",
        "endpoint": "/admin/stats",
        "ui_flag": "admin_panel_ui",
        "api_guard_flag": "admin_api_guard",
        "severity": "high",
        "title": "UI-Hidden but API-Open Admin Endpoint",
        "description": (
            "Admin panel UI button is disabled via 'admin_panel_ui', yet '/admin/stats' API remains open "
            "and unauthenticated because 'admin_api_guard' is disabled. Attackers querying the API directly bypass the UI."
        ),
        "status": "vulnerable" if (not admin_ui_state and not admin_api_state) else "guarded",
    })

    # Flaw 2: Payment auth protection
    payment_state = flags_map.get("payment_auth_required", {}).get("states", {}).get("production", {}).get("enabled", True)
    flaws.append({
        "flaw_id": "FLAW-002",
        "category": "payment_guard",
        "endpoint": "/payment",
        "flag": "payment_auth_required",
        "severity": "critical",
        "title": "Payment Authorization Guard",
        "description": "Protects /payment against unauthorized checkout execution. Must remain enabled in production.",
        "status": "guarded" if payment_state else "vulnerable",
    })

    return {
        "nodes": nodes,
        "edges": edges,
        "flaws": flaws,
        "findings": flaws,
        "critical_endpoints": critical_endpoints,
        "summary": {
            "total_endpoints": len(critical_endpoints),
            "total_flags": len(key_flags),
            "vulnerable_flaws": sum(1 for f in flaws if f.get("status") == "vulnerable"),
        },
    }
