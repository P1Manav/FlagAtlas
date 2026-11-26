"""AST Code Scanner for Target Application (demo-shop)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from app.config import WORKSPACE_ROOT

DEMOSHOP_DIR = WORKSPACE_ROOT / "demo-shop"


def scan_demoshop_code() -> dict[str, Any]:
    """Scan demo-shop source files using AST to extract flag usages and endpoints."""
    flag_refs: dict[str, list[dict[str, Any]]] = {}
    endpoints: list[dict[str, Any]] = []

    if not DEMOSHOP_DIR.exists():
        return {"flag_refs": flag_refs, "endpoints": endpoints}

    app_file = DEMOSHOP_DIR / "app.py"
    if not app_file.exists():
        return {"flag_refs": flag_refs, "endpoints": endpoints}

    rel_file = "demo-shop/app.py"
    source_text = app_file.read_text(encoding="utf-8")
    tree = ast.parse(source_text, filename=str(app_file))

    for node in ast.walk(tree):
        # Look for function definitions with route decorators
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_name = node.name
            func_line = node.lineno
            routes_for_func: list[tuple[str, str]] = []  # (method, path)

            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                    # app.get("/route"), app.post("/route")
                    method = dec.func.attr.upper()
                    if method in ("GET", "POST", "PUT", "DELETE", "PATCH") and dec.args:
                        arg0 = dec.args[0]
                        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                            routes_for_func.append((method, arg0.value))

            for method, path in routes_for_func:
                endpoints.append(
                    {
                        "method": method,
                        "path": path,
                        "function": func_name,
                        "file": rel_file,
                        "line": func_line,
                    }
                )

            # Walk inside the function to find flag checks
            for subnode in ast.walk(node):
                if isinstance(subnode, ast.Call) and isinstance(subnode.func, ast.Name):
                    fn_name = subnode.func.id
                    if fn_name in ("is_feature_enabled", "is_client_feature_enabled", "get_feature_value"):
                        if subnode.args:
                            arg0 = subnode.args[0]
                            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                                flag_name = arg0.value
                                associated_route = routes_for_func[0][1] if routes_for_func else None
                                ref_item = {
                                    "file": rel_file,
                                    "line": subnode.lineno,
                                    "function": func_name,
                                    "route": associated_route,
                                    "call_type": fn_name,
                                }
                                flag_refs.setdefault(flag_name, []).append(ref_item)

    # Also scan flag_client.py for any module-level references
    fc_file = DEMOSHOP_DIR / "flag_client.py"
    if fc_file.exists():
        fc_text = fc_file.read_text(encoding="utf-8")
        fc_tree = ast.parse(fc_text, filename=str(fc_file))
        for subnode in ast.walk(fc_tree):
            if isinstance(subnode, ast.Call) and isinstance(subnode.func, ast.Name):
                fn_name = subnode.func.id
                if fn_name in ("is_feature_enabled", "is_client_feature_enabled", "get_feature_value"):
                    if subnode.args and isinstance(subnode.args[0], ast.Constant) and isinstance(subnode.args[0].value, str):
                        flag_name = subnode.args[0].value
                        flag_refs.setdefault(flag_name, []).append(
                            {
                                "file": "demo-shop/flag_client.py",
                                "line": subnode.lineno,
                                "function": "flag_client",
                                "route": None,
                                "call_type": fn_name,
                            }
                        )

    return {"flag_refs": flag_refs, "endpoints": endpoints}


_SCAN_CACHE: dict[str, Any] | None = None


def get_cached_code_map(force_refresh: bool = False) -> dict[str, Any]:
    global _SCAN_CACHE
    if _SCAN_CACHE is None or force_refresh:
        _SCAN_CACHE = scan_demoshop_code()
    return _SCAN_CACHE


def get_code_scan(force_refresh: bool = False) -> dict[str, Any]:
    return get_cached_code_map(force_refresh=force_refresh)

