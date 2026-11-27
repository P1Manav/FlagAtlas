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
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/attack-surface",
    tags=["attack-surface"],
    dependencies=[Depends(require_self_flag("flagatlas_attack_graph"))],
)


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
            if "label" not in payload and "name" in payload:
                payload["label"] = payload["name"]
            nodes.append(payload)
            node_ids.add(node_id)

    # 1. Add all scanned source and template files
    scanned_files = set(scan.get("scanned_files", []))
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
                "guards": ep.get("guards", []),
                "ui_only_flags": ep.get("ui_only_flags", []),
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

    # 4. Generic flaw discovery from scanner endpoint classification + live network probe
    demoshop_base = getattr(settings, "demo_shop_url", "http://127.0.0.1:8200").rstrip("/")
    flaws: list[dict[str, Any]] = []
    flaw_counter = 1

    # Map each route to its controlling flags
    route_to_flags: dict[str, list[str]] = {}
    for fname, refs in flag_refs.items():
        for ref in refs:
            rt = ref.get("route")
            if rt:
                route_to_flags.setdefault(rt, []).append(fname)

    # Process critical or guarded endpoints
    seen_endpoints = set()
    for ep in endpoints:
        path = ep["path"]
        if path in seen_endpoints:
            continue
        seen_endpoints.add(path)

        category = ep.get("category", "general")
        is_crit = ep.get("is_critical", False)
        controlling_flags = list(set(route_to_flags.get(path, [])))

        # Find guard flags (flags with guard/auth/gate/required in name or tags)
        guard_flags = [
            f for f in controlling_flags
            if any(k in f.lower() for k in ("guard", "auth", "gate", "required", "strict"))
        ]

        if not guard_flags and not is_crit:
            continue

        # Check guard flag states in production
        all_guards_on = True
        off_guards = []
        for gf in guard_flags:
            st = flags_map.get(gf, {}).get("states", {}).get("production", {}).get("enabled", True)
            if not st:
                all_guards_on = False
                off_guards.append(gf)

        # Execute generic live network probe
        probe_headers = {"Content-Type": "application/json"} if ep["method"] in ("POST", "PUT") else {}
        probe_data = b'{"amount": 100}' if ep["method"] in ("POST", "PUT") else None
        probe_code, _ = _safe_fetch(f"{demoshop_base}{path}", headers=probe_headers, data=probe_data)

        # Generic rule: Any endpoint whose guard flag is OFF and probe succeeds (200), or
        # critical endpoint open without auth => vulnerable
        is_probe_open = (probe_code == 200)
        is_vulnerable = (len(off_guards) > 0 and is_probe_open) or (len(off_guards) > 0) or (is_crit and not all_guards_on)

        # Special UI-hidden API-open check: if UI flag exists and is OFF, but API is open
        ui_flags = [f for f in controlling_flags if "ui" in f.lower() or "panel" in f.lower()]
        ui_hidden = any(not flags_map.get(uf, {}).get("states", {}).get("production", {}).get("enabled", False) for uf in ui_flags)

        severity = "critical" if category in ("payment", "auth") else ("high" if category == "admin" else "medium")
        flaw_id = f"FLAW-{flaw_counter:03d}"
        flaw_counter += 1

        flaws.append({
            "flaw_id": flaw_id,
            "category": "ui_hidden_api_open" if ui_hidden and is_vulnerable else (f"{category}_guard" if category != "general" else "endpoint_guard"),
            "endpoint": path,
            "method": ep["method"],
            "guard_flags": guard_flags or controlling_flags,
            "off_guards": off_guards,
            "severity": severity,
            "title": f"Unprotected {category.title()} Endpoint: {path}",
            "description": (
                f"Endpoint '{path}' ({ep['method']}) governed by {guard_flags or controlling_flags}. "
                f"Evaluated with live probe status code {probe_code}."
            ),
            "status": "vulnerable" if is_vulnerable else "guarded",
            "probe_status_code": probe_code if probe_code != 502 else None,
            "probe_executed": probe_code != 502,
        })

    critical_flaws = [
        {
            "id": f["flaw_id"],
            "title": f["title"],
            "severity": f["severity"],
            "endpoint": f["endpoint"],
            "flag": ", ".join(f.get("off_guards") or f.get("guard_flags") or []),
            "description": f["description"],
            "live_probe_status": f"HTTP {f['probe_status_code']} ({f['status'].upper()})" if f.get("probe_status_code") else f["status"].upper(),
        }
        for f in flaws
        if f.get("status") == "vulnerable"
    ]

    return {
        "nodes": nodes,
        "edges": edges,
        "flaws": flaws,
        "critical_flaws": critical_flaws,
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
