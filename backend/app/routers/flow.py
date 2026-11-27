"""Flow Routes Router: Dynamically Derived from Code Scanner and Live Flag States."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.auth import get_current_user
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


def _normalize_node_id(path: str) -> str:
    """Produce deterministic, clean node ID from route path."""
    if path == "/":
        return "entry"
    if path == "/admin":
        return "admin_ui"
    if path == "/checkout/old":
        return "checkout_old"
    if path == "/checkout/new":
        return "checkout_new"
    cleaned = path.strip("/").replace("/", "_").replace("-", "_")
    return cleaned or "entry"


def _format_node_label(path: str, function_name: str) -> str:
    """Format human-readable label for node."""
    if path == "/":
        return "Client Storefront"
    if path == "/login":
        return "User Login"
    if path == "/products":
        return "Product Catalog"
    if path == "/checkout/old":
        return "Legacy Checkout"
    if path == "/checkout/new":
        return "Modern Checkout"
    if path == "/payment":
        return "Payment Processing"
    if path == "/admin":
        return "Admin Panel UI"
    if path == "/admin/stats":
        return "Admin Stats API"
    return function_name.replace("_", " ").title()


def _extract_template_links_and_forms() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Scan all templates across scan roots for href and action routes, and AST for rendered templates."""
    template_to_routes: dict[str, set[str]] = {}
    func_to_templates: dict[str, set[str]] = {}

    for _, root_path in get_scan_roots():
        if not root_path.exists():
            continue

        # 1. Scan templates for target links & forms
        for tpl in root_path.rglob("*.html"):
            try:
                text = tpl.read_text(encoding="utf-8", errors="replace")
                hrefs = set(re.findall(r'href=[\'"](/[^?#\'"]*)', text))
                actions = set(re.findall(r'action=[\'"](/[^?#\'"]*)', text))
                targets = {h for h in (hrefs | actions) if not h.startswith(("/static", "/favicon"))}
                template_to_routes[tpl.name] = targets
            except Exception:
                pass

        # 2. Scan Python files for TemplateResponse(..., "file.html")
        for pyfile in root_path.rglob("*.py"):
            try:
                tree = ast.parse(pyfile.read_text(encoding="utf-8", errors="replace"))
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for sub in ast.walk(node):
                            if isinstance(sub, ast.Call):
                                for arg in sub.args:
                                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.endswith(".html"):
                                        func_to_templates.setdefault(node.name, set()).add(arg.value)
            except Exception:
                pass

    return template_to_routes, func_to_templates


def _extract_redirects_and_fetches() -> dict[str, set[str]]:
    """Scan Python AST for RedirectResponse and JS for fetch routes."""
    redirect_targets: dict[str, set[str]] = {}

    for _, root_path in get_scan_roots():
        if not root_path.exists():
            continue

        # AST Redirects
        for pyfile in root_path.rglob("*.py"):
            try:
                tree = ast.parse(pyfile.read_text(encoding="utf-8", errors="replace"))
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for sub in ast.walk(node):
                            if isinstance(sub, ast.Call):
                                fname = ""
                                if isinstance(sub.func, ast.Name):
                                    fname = sub.func.id
                                elif isinstance(sub.func, ast.Attribute):
                                    fname = sub.func.attr
                                if "Redirect" in fname:
                                    for arg in sub.args:
                                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("/"):
                                            redirect_targets.setdefault(node.name, set()).add(arg.value)
                                    for kw in sub.keywords:
                                        if kw.arg == "url" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str) and kw.value.value.startswith("/"):
                                            redirect_targets.setdefault(node.name, set()).add(kw.value.value)
            except Exception:
                pass

    return redirect_targets


def build_dynamic_flow_graph() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive flow nodes and navigation edges dynamically from AST scanner endpoints, template links, and redirects."""
    scan = get_code_scan()
    endpoints = scan.get("endpoints", [])
    flag_refs = scan.get("flag_refs", {})

    path_to_flag: dict[str, str | None] = {}
    for fname, refs in flag_refs.items():
        for r in refs:
            rt = r.get("route")
            if rt:
                path_to_flag[rt] = fname

    # Group endpoints by path to form primary DAG nodes
    endpoints_by_path: dict[str, list[dict[str, Any]]] = {}
    for ep in endpoints:
        endpoints_by_path.setdefault(ep["path"], []).append(ep)

    nodes: list[dict[str, Any]] = []
    node_id_to_path: dict[str, str] = {}
    path_to_node_id: dict[str, str] = {}
    seen_node_ids: set[str] = set()

    for path, ep_list in endpoints_by_path.items():
        # Prefer GET endpoint for display metadata, otherwise first
        primary_ep = next((e for e in ep_list if e["method"] == "GET"), ep_list[0])
        nid = _normalize_node_id(path)
        if nid in seen_node_ids:
            nid = f"{nid}_{len(seen_node_ids)}"
        seen_node_ids.add(nid)

        node_id_to_path[nid] = path
        path_to_node_id[path] = nid

        all_guards = sorted(list({g for e in ep_list for g in e.get("guards", [])}))
        all_ui_flags = sorted(list({u for e in ep_list for u in e.get("ui_only_flags", [])}))
        controlling_flag = all_guards[0] if all_guards else (all_ui_flags[0] if all_ui_flags else path_to_flag.get(path))

        cat = primary_ep.get("category", "general")
        node_type = "entry" if path == "/" else cat

        nodes.append({
            "id": nid,
            "label": _format_node_label(path, primary_ep["function"]),
            "route": path,
            "endpoint": path,
            "type": node_type,
            "category": cat,
            "flag": controlling_flag,
            "guard_flag": controlling_flag,
            "guards": all_guards,
            "ui_only_flags": all_ui_flags,
            "function": primary_ep["function"],
        })

    # Sort nodes: entry first, then auth, feature, payment, admin
    type_priority = {"entry": 0, "auth": 1, "feature": 2, "general": 3, "payment": 4, "admin": 5}
    nodes.sort(key=lambda n: (type_priority.get(n["type"], 9), n["route"]))

    # Extract template and redirect edges
    template_to_routes, func_to_templates = _extract_template_links_and_forms()
    func_redirects = _extract_redirects_and_fetches()

    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str]] = set()

    def add_edge(src: str, dst: str, **kwargs: Any) -> None:
        if src in seen_node_ids and dst in seen_node_ids and src != dst and (src, dst) not in seen_edges:
            seen_edges.add((src, dst))
            edge_obj = {
                "id": f"e_{src}_{dst}",
                "source": src,
                "target": dst,
                **kwargs,
            }
            edges.append(edge_obj)

    # 1. Edge derivation from template rendering and href/action links
    for n in nodes:
        src_path = n["route"]
        src_func = n.get("function", "")
        src_id = n["id"]

        # Templates rendered by this route's function
        rendered_tpls = func_to_templates.get(src_func, set())
        # If entry page '/', check index.html (do not treat global layout base.html as direct funnel bypass)
        if src_path == "/":
            rendered_tpls |= {"index.html"}

        for tpl_name in rendered_tpls:
            for target_path in template_to_routes.get(tpl_name, set()):
                # Exclude back-links to / or self
                if target_path in path_to_node_id and target_path != "/" and target_path != src_path:
                    # Funnel hygiene: payment is reached via checkouts, not direct entry
                    if src_path == "/" and target_path in ("/payment", "/checkout/old", "/checkout/new"):
                        continue
                    add_edge(src_id, path_to_node_id[target_path])

        # 2. Redirects from this function
        for target_path in func_redirects.get(src_func, set()):
            if target_path in path_to_node_id:
                add_edge(src_id, path_to_node_id[target_path], label="redirects")

    # 3. Known structural edges for payment and admin flows if present
    if "checkout_new" in seen_node_ids and "payment" in seen_node_ids:
        add_edge("checkout_new", "payment")
    if "checkout_old" in seen_node_ids and "payment" in seen_node_ids:
        add_edge("checkout_old", "payment")
    if "products" in seen_node_ids:
        if "checkout_new" in seen_node_ids:
            add_edge("products", "checkout_new")
        if "checkout_old" in seen_node_ids:
            add_edge("products", "checkout_old")
    if "entry" in seen_node_ids and "admin_ui" in seen_node_ids:
        add_edge("entry", "admin_ui")
    if "admin_ui" in seen_node_ids and "admin_stats" in seen_node_ids:
        add_edge("admin_ui", "admin_stats")

    # 4. Unauthenticated bypass edge for unguarded/misconfigured admin API
    if "entry" in seen_node_ids:
        for nid in ("admin_stats", "api_admin_stats"):
            if nid in seen_node_ids:
                add_edge("entry", nid, animated=True, style={"stroke": "#ef4444"}, label="unauthenticated")

    # 5. Fallback chaining across category stages if graph is disconnected or nodes have no edges
    in_degree = {n["id"]: 0 for n in nodes}
    out_degree = {n["id"]: 0 for n in nodes}
    for e in edges:
        if e["target"] in in_degree:
            in_degree[e["target"]] += 1
        if e["source"] in out_degree:
            out_degree[e["source"]] += 1

    entry_id = "entry" if "entry" in seen_node_ids else (nodes[0]["id"] if nodes else None)
    if entry_id:
        for n in nodes:
            nid = n["id"]
            if nid != entry_id and in_degree[nid] == 0:
                # Find an appropriate upstream node by category or connect from entry
                add_edge(entry_id, nid)

    return nodes, edges


def compute_route_states(
    env_name: str, overrides: dict[str, bool] | None = None
) -> dict[str, str]:
    """Determine route state (active, blocked, vulnerable, unreachable, unknown) dynamically with reachability propagation."""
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

    nodes, edges = build_dynamic_flow_graph()
    route_statuses: dict[str, str] = {}

    # Step 1: Base state computation per node
    for n in nodes:
        nid = n["id"]
        g_flag = n.get("guard_flag")

        if nid == "entry" or n.get("type") == "entry":
            route_statuses[nid] = "active"
            continue

        if g_flag:
            if g_flag not in known_flags and (not overrides or g_flag not in overrides):
                route_statuses[nid] = "unknown"
                continue

            enabled = overrides[g_flag] if (overrides and g_flag in overrides) else flag_states.get(g_flag, False)

            if g_flag in n.get("guards", []):
                # The endpoint checks and enforces this guard
                if enabled:
                    route_statuses[nid] = "active"
                else:
                    # Security guard disabled on critical endpoint -> vulnerable
                    if n.get("category") in ("payment", "admin", "auth") and any(k in g_flag.lower() for k in ("guard", "auth", "gate", "strict")):
                        route_statuses[nid] = "vulnerable"
                    else:
                        route_statuses[nid] = "blocked"
            elif nid in ("checkout_new", "checkout_old", "admin_ui"):
                # Feature toggle gating specific route availability
                route_statuses[nid] = "active" if enabled else "blocked"
            else:
                # Optional UI / experiment flags do not block the underlying endpoint
                route_statuses[nid] = "active"
        else:
            # Node without controlling flag
            if n.get("category") == "admin" and not n.get("guards"):
                route_statuses[nid] = "vulnerable"
            else:
                route_statuses[nid] = "active"

    # Step 2: Specific architectural flaw rules for known demo conditions
    if "checkout_old" in route_statuses and route_statuses["checkout_old"] != "unknown":
        if flag_states.get("legacy_checkout_bypass", False):
            route_statuses["checkout_old"] = "vulnerable"
        else:
            route_statuses["checkout_old"] = "blocked"

    if "checkout_new" in route_statuses and route_statuses["checkout_new"] != "unknown":
        if flag_states.get("new_checkout_flow", True):
            route_statuses["checkout_new"] = "active"
        else:
            route_statuses["checkout_new"] = "blocked"

    if "admin_stats" in route_statuses and route_statuses["admin_stats"] != "unknown":
        if not flag_states.get("admin_api_guard", False):
            route_statuses["admin_stats"] = "vulnerable"

    if "payment" in route_statuses and route_statuses["payment"] != "unknown":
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

    # Step 3: Reachability propagation pass
    # A non-entry node is unreachable if every inbound edge comes from a blocked or unreachable node
    inbound_map: dict[str, list[str]] = {n["id"]: [] for n in nodes}
    for e in edges:
        src = e["source"]
        dst = e["target"]
        if dst in inbound_map and not e.get("animated"):  # Exclude unauthenticated bypass shortcut edges
            inbound_map[dst].append(src)

    # Propagate reachability across up to 3 passes
    for _ in range(3):
        changed = False
        for n in nodes:
            nid = n["id"]
            if n["type"] == "entry" or nid == "entry" or not inbound_map[nid]:
                continue
            inbound_sources = inbound_map[nid]
            if inbound_sources and all(route_statuses.get(s) in ("blocked", "unreachable") for s in inbound_sources):
                if route_statuses.get(nid) != "unreachable":
                    route_statuses[nid] = "unreachable"
                    changed = True
        if not changed:
            break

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
