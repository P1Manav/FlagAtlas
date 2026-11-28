"""Generic AST and Multi-Source Code Scanner for Target Applications with mtime Caching."""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path
from typing import Any

import yaml

from app.config import WORKSPACE_ROOT

# Default fallback scanner policies if policies/scanner.yaml is missing
DEFAULT_SDK_CALLS = [
    "is_feature_enabled",
    "is_client_feature_enabled",
    "get_feature_value",
    "has_feature",
    "get_flag",
    "is_enabled",
]

DEFAULT_JS_PATTERNS = [
    "hasFeature",
    "getValue",
    "isFeatureEnabled",
    "isEnabled",
]

DEFAULT_ENDPOINT_CATEGORIES = {
    "admin": ["admin", "stats", "management", "internal", "dashboard"],
    "payment": ["payment", "pay", "checkout", "billing", "invoice"],
    "auth": ["login", "logout", "auth", "session", "user", "signup", "register"],
}

DEFAULT_CRITICAL_CATEGORIES = ["admin", "payment", "auth"]


def load_scanner_config() -> dict[str, Any]:
    """Load configuration from policies/scanner.yaml or fallback to built-in defaults."""
    cfg_path = WORKSPACE_ROOT / "policies" / "scanner.yaml"
    if cfg_path.exists():
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if isinstance(data, dict):
                    return {
                        "sdk_calls": list(data.get("sdk_calls", DEFAULT_SDK_CALLS)),
                        "js_patterns": list(data.get("js_patterns", DEFAULT_JS_PATTERNS)),
                        "endpoint_categories": dict(data.get("endpoint_categories", DEFAULT_ENDPOINT_CATEGORIES)),
                        "critical_categories": list(data.get("critical_categories", DEFAULT_CRITICAL_CATEGORIES)),
                    }
        except Exception:
            pass

    return {
        "sdk_calls": DEFAULT_SDK_CALLS,
        "js_patterns": DEFAULT_JS_PATTERNS,
        "endpoint_categories": DEFAULT_ENDPOINT_CATEGORIES,
        "critical_categories": DEFAULT_CRITICAL_CATEGORIES,
    }


def get_scan_roots() -> list[tuple[str, Path]]:
    """Return list of (root_name, absolute_path) tuples configured via FLAGATLAS_SCAN_ROOTS."""
    env_roots = os.environ.get("FLAGATLAS_SCAN_ROOTS", "demo-shop")
    roots: list[tuple[str, Path]] = []
    for r in env_roots.split(","):
        cleaned = r.strip()
        if not cleaned:
            continue
        p = Path(cleaned)
        if not p.is_absolute():
            p = WORKSPACE_ROOT / cleaned
        if p.exists():
            roots.append((cleaned, p.resolve()))
    if not roots:
        # Fallback to demo-shop if configured path does not exist
        d_p = WORKSPACE_ROOT / "demo-shop"
        if d_p.exists():
            roots.append(("demo-shop", d_p.resolve()))
    return roots


def classify_endpoint(path: str, function_name: str, config: dict[str, Any] | None = None) -> tuple[str, bool]:
    """Classify endpoint category into admin, payment, auth, or general and determine if critical."""
    cfg = config or load_scanner_config()
    p_lower = path.lower()
    fn_lower = function_name.lower()

    for category, keywords in cfg["endpoint_categories"].items():
        if any(k in p_lower or k in fn_lower for k in keywords):
            is_crit = category in cfg["critical_categories"]
            return category, is_crit

    return "general", False


def _extract_flag_from_call(node: ast.AST, sdk_calls: set[str]) -> str | None:
    """Extract flag name argument from an AST Call node if it matches an SDK function."""
    if isinstance(node, ast.Call):
        func_id = None
        if isinstance(node.func, ast.Name):
            func_id = node.func.id
        elif isinstance(node.func, ast.Attribute):
            func_id = node.func.attr

        if func_id in sdk_calls and node.args:
            arg0 = node.args[0]
            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                return arg0.value
    return None


def _extract_guards_and_ui_flags(
    func_node: ast.FunctionDef | ast.AsyncFunctionDef,
    sdk_calls: set[str],
) -> tuple[list[str], list[str]]:
    """Detect guards (flags causing raise/error status/abort) vs ui_only_flags in a handler."""
    local_vars: dict[str, str] = {}
    func_flags: set[str] = set()

    for n in ast.walk(func_node):
        if isinstance(n, ast.Assign):
            fl = _extract_flag_from_call(n.value, sdk_calls)
            if fl:
                func_flags.add(fl)
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        local_vars[t.id] = fl
        else:
            fl = _extract_flag_from_call(n, sdk_calls)
            if fl:
                func_flags.add(fl)

    guards: set[str] = set()
    for n in ast.walk(func_node):
        if isinstance(n, ast.If):
            test_flags: set[str] = set()
            for sub in ast.walk(n.test):
                if isinstance(sub, ast.Name) and sub.id in local_vars:
                    test_flags.add(local_vars[sub.id])
                else:
                    fl = _extract_flag_from_call(sub, sdk_calls)
                    if fl:
                        test_flags.add(fl)

            if test_flags:
                is_guard = False
                # Inspect statement branches in the If node
                for branch in (n.body, n.orelse):
                    for stmt in branch:
                        for sub in ast.walk(stmt):
                            if isinstance(sub, ast.Raise):
                                is_guard = True
                            elif isinstance(sub, ast.Return) and sub.value:
                                # Status code >= 400 check
                                for kw in getattr(sub.value, "keywords", []):
                                    if kw.arg == "status_code" and isinstance(kw.value, ast.Constant):
                                        if isinstance(kw.value.value, int) and kw.value.value >= 400:
                                            is_guard = True
                                if isinstance(sub.value, ast.Call) and isinstance(sub.value.func, (ast.Name, ast.Attribute)):
                                    fname = sub.value.func.id if isinstance(sub.value.func, ast.Name) else sub.value.func.attr
                                    if "Response" in fname or fname == "abort":
                                        is_guard = True
                if is_guard:
                    guards.update(test_flags)

    ui_only = sorted(func_flags - guards)
    return sorted(guards), ui_only


def scan_codebase() -> dict[str, Any]:
    """Scan all configured roots for Python AST flag references, JS patterns, and Jinja templates."""
    config = load_scanner_config()
    sdk_calls = set(config["sdk_calls"])
    js_patterns = config["js_patterns"]

    flag_refs: dict[str, list[dict[str, Any]]] = {}
    endpoints: list[dict[str, Any]] = []
    exposure_map: dict[str, dict[str, Any]] = {}
    scanned_files: set[str] = set()

    scan_roots = get_scan_roots()

    # Step 1: AST Variable Tracing across Python files to map template variables to flags
    # Maps variable_name -> flag_name dynamically
    var_to_flag_map: dict[str, str] = {}
    py_files_by_root: list[tuple[str, Path, str]] = []

    for root_name, root_path in scan_roots:
        for py_file in root_path.rglob("*.py"):
            # Skip virtual environments and __pycache__
            if any(part in py_file.parts for part in (".venv", "venv", "__pycache__", ".git")):
                continue
            rel_path = f"{root_name}/{py_file.relative_to(root_path).as_posix()}"
            scanned_files.add(rel_path)
            py_files_by_root.append((root_name, py_file, rel_path))

            try:
                source_text = py_file.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(source_text, filename=str(py_file))
            except Exception:
                continue

            for node in ast.walk(tree):
                # 1. Variable assignments: x = is_feature_enabled("flag")
                if isinstance(node, ast.Assign):
                    fl = _extract_flag_from_call(node.value, sdk_calls)
                    if fl:
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                var_to_flag_map[target.id] = fl
                # 2. Dictionary elements: {"var_key": x} or {"var_key": is_feature_enabled("flag")}
                elif isinstance(node, ast.Dict):
                    for k, v in zip(node.keys, node.values):
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            k_name = k.value
                            fl = _extract_flag_from_call(v, sdk_calls)
                            if fl:
                                var_to_flag_map[k_name] = fl
                            elif isinstance(v, ast.Name) and v.id in var_to_flag_map:
                                var_to_flag_map[k_name] = var_to_flag_map[v.id]

    # Step 2: Extract endpoints and AST flag checks from Python files
    for root_name, py_file, rel_path in py_files_by_root:
        try:
            source_text = py_file.read_text(encoding="utf-8", errors="replace")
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

                guards, ui_only = _extract_guards_and_ui_flags(node, sdk_calls)

                for method, path in routes_for_func:
                    category, is_critical = classify_endpoint(path, func_name, config)
                    endpoints.append(
                        {
                            "method": method,
                            "path": path,
                            "function": func_name,
                            "file": rel_path,
                            "line": func_line,
                            "category": category,
                            "is_critical": is_critical,
                            "guards": guards,
                            "ui_only_flags": ui_only,
                        }
                    )

                # Scan function body for all flag checks
                for subnode in ast.walk(node):
                    fl = _extract_flag_from_call(subnode, sdk_calls)
                    if fl:
                        fn_name = ""
                        default_val = None
                        if isinstance(subnode, ast.Call):
                            if isinstance(subnode.func, ast.Name):
                                fn_name = subnode.func.id
                            elif isinstance(subnode.func, ast.Attribute):
                                fn_name = subnode.func.attr

                            # Extract default value argument if passed in SDK call
                            # e.g., get_feature_value(flag, user_id, default="60") or 3rd positional
                            if len(subnode.args) >= 3 and isinstance(subnode.args[2], ast.Constant):
                                default_val = str(subnode.args[2].value)
                            for kw in getattr(subnode, "keywords", []):
                                if kw.arg == "default" and isinstance(kw.value, ast.Constant):
                                    default_val = str(kw.value.value)

                        associated_route = routes_for_func[0][1] if routes_for_func else None
                        flag_refs.setdefault(fl, []).append(
                            {
                                "file": rel_path,
                                "line": subnode.lineno,
                                "function": func_name,
                                "route": associated_route,
                                "call_type": fn_name or "sdk_call",
                                "default_value": default_val,
                            }
                        )

    # Step 3: Scan JavaScript / TypeScript files for client SDK patterns
    js_regex_pattern = re.compile(
        rf"""(?:{'|'.join(js_patterns)})\(\s*["']([^"']+)["']"""
    )
    for root_name, root_path in scan_roots:
        for js_file in root_path.rglob("*"):
            if js_file.is_file() and js_file.suffix in (".js", ".ts"):
                if any(part in js_file.parts for part in (".venv", "node_modules", "dist", "build", "__pycache__")):
                    continue
                rel_path = f"{root_name}/{js_file.relative_to(root_path).as_posix()}"
                scanned_files.add(rel_path)
                try:
                    lines = js_file.read_text(encoding="utf-8", errors="replace").splitlines()
                    for line_idx, line_text in enumerate(lines, 1):
                        for match in js_regex_pattern.finditer(line_text):
                            flag_name = match.group(1)
                            flag_refs.setdefault(flag_name, []).append(
                                {
                                    "file": rel_path,
                                    "line": line_idx,
                                    "function": "client_js",
                                    "route": f"/{js_file.relative_to(root_path).as_posix()}",
                                    "call_type": "client_flag_eval",
                                }
                            )
                except Exception:
                    pass

    # Step 4: Scan Jinja / HTML templates using derived AST variable tracing
    all_discovered_flags = set(flag_refs.keys())

    for root_name, root_path in scan_roots:
        for tpl_file in root_path.rglob("*"):
            if tpl_file.is_file() and tpl_file.suffix in (".html", ".jinja", ".jinja2", ".j2"):
                if any(part in tpl_file.parts for part in (".venv", "node_modules", "dist", "__pycache__")):
                    continue
                rel_path = f"{root_name}/{tpl_file.relative_to(root_path).as_posix()}"
                scanned_files.add(rel_path)

                try:
                    lines = tpl_file.read_text(encoding="utf-8", errors="replace").splitlines()
                    for line_idx, line_text in enumerate(lines, 1):
                        seen_tokens_on_line = set()
                        for var_match in re.finditer(r"\b([a-zA-Z0-9_]{3,})\b", line_text):
                            token = var_match.group(1)
                            if token in seen_tokens_on_line:
                                continue
                            seen_tokens_on_line.add(token)

                            resolved_flag = None
                            if token in var_to_flag_map:
                                resolved_flag = var_to_flag_map[token]
                            elif token in all_discovered_flags:
                                resolved_flag = token

                            if resolved_flag:
                                flag_refs.setdefault(resolved_flag, []).append(
                                    {
                                        "file": rel_path,
                                        "line": line_idx,
                                        "function": "template_render",
                                        "route": None,
                                        "call_type": f"jinja_context:{token}",
                                    }
                                )
                except Exception:
                    pass

    # Step 5: Build Exposure Map
    for flag_name, refs in flag_refs.items():
        routes = list({r["route"] for r in refs if r.get("route")})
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
        "scanned_files": sorted(scanned_files),
        "derived_template_vars": var_to_flag_map,
    }


# State tracking for mtime-based cache invalidation
_SCAN_CACHE: dict[str, Any] | None = None
_CACHE_MTIMES: dict[str, float] = {}


def _get_tracked_files_mtime() -> dict[str, float]:
    """Collect mtimes of all tracked files across all scan roots."""
    mtimes: dict[str, float] = {}
    for _, root_path in get_scan_roots():
        if not root_path.exists():
            continue
        for p in root_path.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".js", ".ts", ".html", ".jinja", ".jinja2", ".j2"):
                if any(part in p.parts for part in (".venv", "node_modules", "dist", "__pycache__")):
                    continue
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
        _SCAN_CACHE = scan_codebase()
        _CACHE_MTIMES = current_mtimes

    return _SCAN_CACHE


def get_code_scan(force_refresh: bool = False) -> dict[str, Any]:
    return get_cached_code_map(force_refresh=force_refresh)
