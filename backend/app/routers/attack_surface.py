"""Attack Surface Graph Router: Multi-File Codebase, Endpoints, and Live Probed Flaws."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.config import settings
from app.db.session import get_connection
from app.sandbox.runner import _safe_fetch
from app.scanner.code_scanner import get_code_scan

router = APIRouter(prefix="/api/attack-surface", tags=["attack-surface"])


@router.get("")
def get_attack_surface(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Build flags/files/endpoints graph from scanner across all demo-shop files and probe live flaws."""
    conn = get_connection()
    flags_map: dict[str, dict[str, Any]] = {}
    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states, is_server_key_only, tags FROM flag_snapshots")
        for r in cur.fetchall():
            try:
                st = json.loads(r["states"]) if r["states"] else {}
            except Exception:
                st = {}
            try:
                tags = json.loads(r["tags"]) if r["tags"] else []
            except Exception:
                tags = []
            flags_map[r["name"]] = {
                "states": st,
                "is_server_key_only": bool(r["is_server_key_only"]),
                "tags": tags,
            }
    finally:
        conn.close()

    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})
    endpoints = scan.get("endpoints", [])

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    node_ids: set[str] = set()

    def add_node(node_id: str, payload: dict[str, Any]) -> None:
        if node_id not in node_ids:
            payload["id"] = node_id
            nodes.append(payload)
            node_ids.add(node_id)

    # 1. Add all scanned source and template files
    scanned_files = {
        "demo-shop/app.py",
        "demo-shop/flag_client.py",
        "demo-shop/static/app.js",
    }
    for refs in flag_refs.values():
        for r in refs:
            if r.get("file"):
                scanned_files.add(r["file"])

    for fpath in sorted(scanned_files):
        f_type = "source" if fpath.endswith(".py") else ("script" if fpath.endswith(".js") else "template")
        add_node(f"file:{fpath}", {"name": fpath, "type": "file", "category": f_type})

    # 2. Add all endpoints discovered by the scanner
    critical_endpoints = []
    for ep in endpoints:
        path = ep["path"]
        ep_id = f"endpoint:{path}"
        category = ep.get("category", "general")
        is_crit = ep.get("is_critical", False)
        if is_crit and path not in critical_endpoints:
            critical_endpoints.append(path)

        add_node(
            ep_id,
            {
                "name": path,
                "path": path,
                "type": "endpoint",
                "method": ep["method"],
                "category": category,
                "is_critical": is_crit,
                "function": ep["function"],
            },
        )
        file_id = f"file:{ep['file']}"
        if file_id in node_ids:
            edges.append({"source": file_id, "target": ep_id, "relation": "defines"})

    # 3. Add flag nodes and link them to endpoints and files
    for fname, refs in flag_refs.items():
        flag_id = f"flag:{fname}"
        f_info = flags_map.get(fname, {})
        add_node(
            flag_id,
            {
                "name": fname,
                "type": "flag",
                "server_only": f_info.get("is_server_key_only", False),
                "tags": f_info.get("tags", []),
            },
        )

        for ref in refs:
            file_id = f"file:{ref['file']}"
            if file_id in node_ids:
                edges.append({"source": file_id, "target": flag_id, "relation": "evaluates"})
            route = ref.get("route")
            if route:
                ep_id = f"endpoint:{route}"
                if ep_id in node_ids:
                    rel = "guards" if any(t in fname for t in ("guard", "auth", "gate")) else "controls"
                    edges.append({"source": flag_id, "target": ep_id, "relation": rel})

    # 4. Probe live endpoints to compute flaws from live state + probe result
    demoshop_base = getattr(settings, "demo_shop_url", "http://127.0.0.1:8200").rstrip("/")
    flaws: list[dict[str, Any]] = []

    # Probe 1: /admin/stats
    admin_ui_state = flags_map.get("admin_panel_ui", {}).get("states", {}).get("production", {}).get("enabled", False)
    admin_api_state = flags_map.get("admin_api_guard", {}).get("states", {}).get("production", {}).get("enabled", False)
    probe_code, _ = _safe_fetch(f"{demoshop_base}/admin/stats")
    is_live_open = (probe_code == 200)

    # Flaw status combines flag states with live network probe
    flaw_001_vulnerable = is_live_open or (not admin_ui_state and not admin_api_state)
    flaws.append({
        "flaw_id": "FLAW-001",
        "category": "ui_hidden_api_open",
        "endpoint": "/admin/stats",
        "ui_flag": "admin_panel_ui",
        "api_guard_flag": "admin_api_guard",
        "severity": "high",
        "title": "UI-Hidden but API-Open Admin Endpoint",
        "description": (
            "Admin panel UI button is hidden via 'admin_panel_ui', yet '/admin/stats' API endpoint "
            "is unauthenticated when 'admin_api_guard' is disabled. Verified via live HTTP probe."
        ),
        "status": "vulnerable" if flaw_001_vulnerable else "guarded",
        "probe_status_code": probe_code if probe_code != 502 else None,
        "probe_executed": probe_code != 502,
    })

    # Probe 2: /payment
    payment_state = flags_map.get("payment_auth_required", {}).get("states", {}).get("production", {}).get("enabled", True)
    pay_probe_code, _ = _safe_fetch(
        f"{demoshop_base}/payment",
        headers={"Content-Type": "application/json"},
        data=b'{"amount": 100}',
    )
    is_pay_unprotected = (pay_probe_code == 200)

    flaw_002_vulnerable = is_pay_unprotected or (not payment_state)
    flaws.append({
        "flaw_id": "FLAW-002",
        "category": "payment_guard",
        "endpoint": "/payment",
        "flag": "payment_auth_required",
        "severity": "critical",
        "title": "Payment Authorization Guard",
        "description": "Protects /payment against unauthenticated order submissions. Confirmed via live probe.",
        "status": "vulnerable" if flaw_002_vulnerable else "guarded",
        "probe_status_code": pay_probe_code if pay_probe_code != 502 else None,
        "probe_executed": pay_probe_code != 502,
    })

    return {
        "nodes": nodes,
        "edges": edges,
        "flaws": flaws,
        "findings": flaws,
        "critical_endpoints": critical_endpoints,
        "scanned_files": sorted(scanned_files),
        "summary": {
            "total_files": len(scanned_files),
            "total_endpoints": len(endpoints),
            "total_flags": len(flag_refs),
            "vulnerable_flaws": sum(1 for f in flaws if f.get("status") == "vulnerable"),
        },
    }
