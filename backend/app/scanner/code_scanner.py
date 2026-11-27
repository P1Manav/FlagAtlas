"""AST and Multi-Source Code Scanner for Target Application (demo-shop) with mtime Caching."""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path
from typing import Any

from app.analyzers.leak_radar import scan_for_leaks
from app.config import WORKSPACE_ROOT

DEMOSHOP_DIR = WORKSPACE_ROOT / "demo-shop"


def classify_endpoint(path: str, function_name: str) -> str:
    """Classify endpoint category into auth, payment, admin, or general."""
    p_lower = path.lower()
    fn_lower = function_name.lower()
    if any(k in p_lower or k in fn_lower for k in ("admin", "stats", "management", "internal")):
        return "admin"
    if any(k in p_lower or k in fn_lower for k in ("payment", "pay", "checkout", "billing", "invoice")):
        return "payment"
    if any(k in p_lower or k in fn_lower for k in ("login", "logout", "auth", "session", "user")):
        return "auth"
    return "general"


def scan_demoshop_code() -> dict[str, Any]:
    """Scan all demo-shop Python files, Jinja templates, and JavaScript client code."""
    flag_refs: dict[str, list[dict[str, Any]]] = {}
    endpoints: list[dict[str, Any]] = []
    exposure_map: dict[str, dict[str, Any]] = {}

    if not DEMOSHOP_DIR.exists():
        return {"flag_refs": flag_refs, "endpoints": endpoints, "exposure_map": exposure_map}

    # 1. Scan Python files (app.py, flag_client.py)
    for py_file in DEMOSHOP_DIR.glob("*.py"):
        rel_path = f"demo-shop/{py_file.name}"
        try:
            source_text = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source_text, filename=str(py_file))
        except Exception:
            continue

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_name = node.name
                func_line = node.lineno
                routes_for_func: list[tuple[str, str]] = []

                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                        method = dec.func.attr.upper()
                        if method in ("GET", "POST", "PUT", "DELETE", "PATCH") and dec.args:
                            arg0 = dec.args[0]
                            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                                routes_for_func.append((method, arg0.value))

                for method, path in routes_for_func:
                    category = classify_endpoint(path, func_name)
                    endpoints.append(
                        {
                            "method": method,
                            "path": path,
                            "function": func_name,
                            "file": rel_path,
                            "line": func_line,
                            "category": category,
                            "is_critical": category in ("admin", "payment", "auth"),
                        }
                    )

                # Scan function body for flag checks
                for subnode in ast.walk(node):
                    if isinstance(subnode, ast.Call) and isinstance(subnode.func, ast.Name):
                        fn_name = subnode.func.id
                        if fn_name in ("is_feature_enabled", "is_client_feature_enabled", "get_feature_value", "has_feature"):
                            if subnode.args and isinstance(subnode.args[0], ast.Constant) and isinstance(subnode.args[0].value, str):
                                flag_name = subnode.args[0].value
                                associated_route = routes_for_func[0][1] if routes_for_func else None
                                flag_refs.setdefault(flag_name, []).append(
                                    {
                                        "file": rel_path,
                                        "line": subnode.lineno,
                                        "function": func_name,
                                        "route": associated_route,
                                        "call_type": fn_name,
                                    }
                                )

    # 2. Scan JavaScript files (static/*.js)
    js_dir = DEMOSHOP_DIR / "static"
    if js_dir.exists():
        for js_file in js_dir.glob("*.js"):
            rel_path = f"demo-shop/static/{js_file.name}"
            try:
                lines = js_file.read_text(encoding="utf-8", errors="replace").splitlines()
                for line_idx, line_text in enumerate(lines, 1):
                    # Match flagClient.hasFeature("flag_name") or flagClient.getValue("flag_name")
                    for match in re.finditer(r"""(?:hasFeature|getValue)\(\s*["']([^"']+)["']""", line_text):
                        flag_name = match.group(1)
                        flag_refs.setdefault(flag_name, []).append(
                            {
                                "file": rel_path,
                                "line": line_idx,
                                "function": "client_js",
                                "route": "/static/" + js_file.name,
                                "call_type": "client_flag_eval",
                            }
                        )
            except Exception:
                pass

    # 3. Scan Jinja templates (templates/*.html)
    tpl_dir = DEMOSHOP_DIR / "templates"
    if tpl_dir.exists():
        # Match template expressions like if promo_active, if new_checkout, if vip_enabled, etc.
        tpl_flag_map = {
            "promo_active": "promo_discount_engine",
            "new_checkout": "new_checkout_flow",
            "vip_enabled": "vip_pricing_override",
            "credit_check": "credit_check_gate",
            "ledger_v2": "order_ledger_v2_migration",
            "banner_variant": "checkout_banner_experiment",
        }
        for tpl_file in tpl_dir.glob("*.html"):
            rel_path = f"demo-shop/templates/{tpl_file.name}"
            try:
                lines = tpl_file.read_text(encoding="utf-8", errors="replace").splitlines()
                for line_idx, line_text in enumerate(lines, 1):
                    for var_name, flag_name in tpl_flag_map.items():
                        if var_name in line_text:
                            flag_refs.setdefault(flag_name, []).append(
                                {
                                    "file": rel_path,
                                    "line": line_idx,
                                    "function": "template_render",
                                    "route": None,
                                    "call_type": f"jinja_context:{var_name}",
                                }
                            )
            except Exception:
                pass

    # 4. Build Secret / PII exposure map
    for flag_name, refs in flag_refs.items():
        routes = list({r["route"] for r in refs if r["route"]})
        exposure_map[flag_name] = {
            "flag_name": flag_name,
            "associated_routes": routes,
            "client_endpoints": [r for r in routes if r in ("/", "/products", "/checkout/old", "/checkout/new", "/payment", "/api/flags/client")],
            "references_count": len(refs),
            "files": list({r["file"] for r in refs}),
        }

    return {
        "flag_refs": flag_refs,
        "endpoints": endpoints,
        "exposure_map": exposure_map,
    }


# State tracking for mtime-based cache invalidation
_SCAN_CACHE: dict[str, Any] | None = None
_CACHE_MTIMES: dict[str, float] = {}


def _get_tracked_files_mtime() -> dict[str, float]:
    """Collect mtimes of all tracked demo-shop source files."""
    mtimes: dict[str, float] = {}
    if not DEMOSHOP_DIR.exists():
        return mtimes
    for p in DEMOSHOP_DIR.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".js", ".html"):
            try:
                mtimes[str(p)] = p.stat().st_mtime
            except Exception:
                pass
    return mtimes


def get_cached_code_map(force_refresh: bool = False) -> dict[str, Any]:
    """Retrieve scanned AST code map, invalidating automatically when files mutate."""
    global _SCAN_CACHE, _CACHE_MTIMES
    current_mtimes = _get_tracked_files_mtime()

    mtimes_changed = current_mtimes != _CACHE_MTIMES
    if _SCAN_CACHE is None or force_refresh or mtimes_changed:
        _SCAN_CACHE = scan_demoshop_code()
        _CACHE_MTIMES = current_mtimes

    return _SCAN_CACHE


def get_code_scan(force_refresh: bool = False) -> dict[str, Any]:
    return get_cached_code_map(force_refresh=force_refresh)
