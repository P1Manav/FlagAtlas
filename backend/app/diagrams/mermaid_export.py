"""Mermaid Diagram Generator for FlagAtlas V6.

Provides auth-protected, self-flag-gated Mermaid diagram export endpoints with
proper clustering (subgraphs), status styling (classDef), sanitized labels,
node metadata indexing, and vulnerability highlighting.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.auth import get_current_user
from app.config import settings
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan
from app.self_flags import require_self_flag

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
ARCH_FILE = ROOT_DIR / "docs" / "architecture.mmd"

diagrams_router = APIRouter(tags=["diagrams"])


def sanitize_label(text: Any, max_len: int = 48) -> str:
    """Sanitize and escape user text for Mermaid labels to prevent injection."""
    if text is None:
        return ""
    # Strip dangerous characters: quotes, backticks, brackets, HTML tags, semicolons
    cleaned = re.sub(r'["\'`<>\[\]\(\);{}\\|\n\r]', " ", str(text))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3] + "..."
    return cleaned


def sanitize_id(raw_id: str) -> str:
    """Produce deterministic, safe alphanumeric node IDs."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", str(raw_id).strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"node_{cleaned}"
    return cleaned


def _get_mermaid_style_classes() -> list[str]:
    """Return consistent classDef declarations matching FlagAtlas design tokens."""
    return [
        "classDef active fill:#1F044D,stroke:#22C55E,stroke-width:1.8px,color:#F8FAFC;",
        "classDef blocked fill:#1F044D,stroke:#F59E0B,stroke-width:1.8px,color:#F8FAFC;",
        "classDef unreachable fill:#1F044D,stroke:#64748B,stroke-width:1px,color:#94A3B8,stroke-dasharray: 4 4;",
        "classDef vulnerable fill:#2E0973,stroke:#EF4444,stroke-width:2.5px,color:#FCA5A5;",
        "classDef critical fill:#2E0973,stroke:#EF4444,stroke-width:2px,color:#FCA5A5;",
        "classDef ownerless fill:#2E0973,stroke:#FFB686,stroke-width:1.8px,color:#FED7AA;",
        "classDef clusterNode fill:#130031,stroke:#CCFFFF,stroke-width:1.2px,color:#CCFFFF;",
    ]


# ---------------------------------------------------------------------------
# 1. Flow Routes Mermaid Export
# ---------------------------------------------------------------------------
def generate_flow_mermaid(
    environment: str = "production",
    overrides: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Generate clustered Mermaid flowchart for Flow Routes with simulation support."""
    overrides = overrides or {}
    conn = get_connection()
    flag_states: dict[str, bool] = {}
    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states FROM flag_snapshots")
        for r in cur.fetchall():
            name = r["name"]
            try:
                st = json.loads(r["states"]) if r["states"] else {}
                val = bool(st.get(environment, {}).get("enabled", False))
            except Exception:
                val = False
            flag_states[name] = val
    finally:
        conn.close()

    # Apply overrides
    for k, v in overrides.items():
        flag_states[k] = v

    scan = get_code_scan()
    endpoints = scan.get("endpoints", [])

    lines = ["flowchart LR"]
    lines.extend(_get_mermaid_style_classes())

    node_index: dict[str, dict[str, Any]] = {}
    node_classes: dict[str, str] = {}
    vulnerable_links: list[int] = []
    link_counter = 0

    # Categorize routes into subgraphs
    clusters: dict[str, list[dict[str, Any]]] = {
        "Public Storefront": [],
        "User Checkout": [],
        "Payment Processing": [],
        "Admin & Operational": [],
        "General API": [],
    }

    for ep in endpoints:
        path = ep["path"]
        category = ep.get("category", "")
        if path in ("/", "/login", "/products") or "public" in category:
            clusters["Public Storefront"].append(ep)
        elif "checkout" in path or "cart" in path:
            clusters["User Checkout"].append(ep)
        elif "payment" in path or "billing" in path:
            clusters["Payment Processing"].append(ep)
        elif "admin" in path or "stats" in path:
            clusters["Admin & Operational"].append(ep)
        else:
            clusters["General API"].append(ep)

    # Build Subgraphs
    for cluster_name, eps in clusters.items():
        if not eps:
            continue
        cluster_id = sanitize_id(f"sub_{cluster_name}")
        lines.append(f"    subgraph {cluster_id} [\"{sanitize_label(cluster_name)}\"]")

        for ep in eps:
            raw_path = ep["path"]
            if raw_path == "/":
                nid = "route_root"
            else:
                clean_path = raw_path.strip("/").replace("/", "_").replace("-", "_")
                nid = sanitize_id(f"route_{clean_path}")
            method = sanitize_label(ep.get("method", "GET"))
            path_lbl = sanitize_label(raw_path)
            guards = [sanitize_label(g) for g in ep.get("guards", [])]

            # Determine route status
            if not guards:
                status = "active"
                guard_sub = "open"
            else:
                guard_name = ep["guards"][0]
                is_enabled = flag_states.get(guard_name, False)
                if raw_path == "/admin/stats" and not is_enabled:
                    # Flaw: UI hidden but API open!
                    status = "vulnerable"
                    guard_sub = f"VULN: {guard_name} disabled but route responds"
                elif is_enabled:
                    status = "active"
                    guard_sub = f"guard: {guard_name}"
                else:
                    status = "blocked"
                    guard_sub = f"blocked: {guard_name}"

            label = f"\"{method} {path_lbl}<br/><small>{guard_sub}</small>\""
            lines.append(f"        {nid}[{label}]")
            node_classes[nid] = status
            node_index[nid] = {
                "kind": "route",
                "route": raw_path,
                "method": method,
                "guards": ep.get("guards", []),
                "file": ep.get("file", ""),
                "status": status,
            }

        lines.append("    end")

    # Define standard business flow connections
    edges_def = [
        ("route_root", "route_products", "browses"),
        ("route_products", "route_checkout_new", "adds to cart"),
        ("route_products", "route_checkout_old", "legacy cart"),
        ("route_checkout_new", "route_payment", "checks out"),
        ("route_checkout_old", "route_payment", "checks out"),
        ("route_root", "route_login", "authenticates"),
        ("route_login", "route_admin", "accesses"),
        ("route_admin", "route_admin_stats", "monitors"),
        ("route_admin", "route_api_admin_stats", "calls api"),
    ]

    for src, dst, label in edges_def:
        if src in node_index and dst in node_index:
            s_status = node_index[dst].get("status")
            if s_status == "vulnerable":
                lines.append(f"    {src} == \"{label}\" ==> {dst}")
                vulnerable_links.append(link_counter)
            else:
                lines.append(f"    {src} -->|\"{label}\"| {dst}")
            link_counter += 1

    # Apply node classes
    for nid, cls in node_classes.items():
        lines.append(f"    class {nid} {cls};")

    for link_idx in vulnerable_links:
        lines.append(f"    linkStyle {link_idx} stroke:#EC4899,stroke-width:3px;")

    mermaid_code = "\n".join(lines)
    return {
        "mermaid": mermaid_code,
        "meta": {
            "type": "flow",
            "environment": environment,
            "total_nodes": len(node_index),
            "vulnerable_count": sum(1 for n in node_index.values() if n["status"] == "vulnerable"),
            "active_count": sum(1 for n in node_index.values() if n["status"] == "active"),
            "blocked_count": sum(1 for n in node_index.values() if n["status"] == "blocked"),
        },
        "node_index": node_index,
    }


# ---------------------------------------------------------------------------
# 2. Attack Surface Mermaid Export
# ---------------------------------------------------------------------------
def generate_attack_surface_mermaid(
    focus: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    """Generate 3-tier Mermaid graph: Feature Flags -> Source Files -> HTTP Endpoints."""
    scan = get_code_scan()
    endpoints = scan.get("endpoints", [])
    flag_refs = scan.get("flag_refs", {})

    conn = get_connection()
    flags_meta: dict[str, dict[str, Any]] = {}
    try:
        cur = conn.cursor()
        cur.execute("SELECT name, states, tags FROM flag_snapshots")
        for r in cur.fetchall():
            try:
                st = json.loads(r["states"]) if r["states"] else {}
            except Exception:
                st = {}
            try:
                tags = json.loads(r["tags"]) if r["tags"] else []
            except Exception:
                tags = []
            flags_meta[r["name"]] = {"states": st, "tags": tags}
    finally:
        conn.close()

    lines = ["flowchart LR"]
    lines.extend(_get_mermaid_style_classes())

    node_index: dict[str, dict[str, Any]] = {}
    node_classes: dict[str, str] = {}
    vulnerable_links: list[int] = []
    link_counter = 0

    # Filter endpoints if category provided
    filtered_endpoints = endpoints
    if category:
        c_low = category.lower()
        filtered_endpoints = [
            ep for ep in endpoints
            if c_low in ep.get("category", "").lower()
            or any(c_low in g.lower() for g in ep.get("guards", []))
            or c_low in ep.get("path", "").lower()
        ]
        if not filtered_endpoints:
            filtered_endpoints = endpoints

    # 1. Subgraph: Feature Flags
    lines.append("    subgraph G_FLAGS [\"Feature Flags\"]")
    relevant_flags = set()
    for ep in filtered_endpoints:
        for g in ep.get("guards", []):
            relevant_flags.add(g)
    if not relevant_flags:
        relevant_flags = set(flags_meta.keys())

    for flag_name in sorted(relevant_flags):
        fid = sanitize_id(f"flag_{flag_name}")
        meta = flags_meta.get(flag_name, {})
        is_crit = any("payment" in str(t).lower() or "auth" in str(t).lower() for t in meta.get("tags", []))
        status = "critical" if is_crit else "active"

        lines.append(f"        {fid}[\"flag: {sanitize_label(flag_name)}\"]")
        node_classes[fid] = status
        node_index[fid] = {
            "kind": "flag",
            "flag": flag_name,
            "status": status,
        }
    lines.append("    end")

    # 2. Subgraph: Source Files
    lines.append("    subgraph G_FILES [\"Source Files\"]")
    files_used = set(ep.get("file", "") for ep in filtered_endpoints if ep.get("file"))
    for f in sorted(files_used):
        fid = sanitize_id(f"file_{f}")
        short_name = sanitize_label(Path(f).name)
        lines.append(f"        {fid}[\"file: {short_name}\"]")
        node_classes[fid] = "clusterNode"
        node_index[fid] = {
            "kind": "file",
            "file": f,
            "status": "normal",
        }
    lines.append("    end")

    # 3. Subgraph: HTTP Endpoints (Grouped by Category)
    lines.append("    subgraph G_ENDPOINTS [\"HTTP Endpoints\"]")
    for ep in filtered_endpoints:
        path = ep["path"]
        eid = sanitize_id(f"ep_{path}")
        method = sanitize_label(ep.get("method", "GET"))
        path_lbl = sanitize_label(path)

        is_vuln = path == "/admin/stats"
        is_crit = ep.get("is_critical", False)
        status = "vulnerable" if is_vuln else ("critical" if is_crit else "active")

        lines.append(f"        {eid}[\"{method} {path_lbl}\"]")
        node_classes[eid] = status
        node_index[eid] = {
            "kind": "endpoint",
            "route": path,
            "method": method,
            "file": ep.get("file", ""),
            "guards": ep.get("guards", []),
            "status": status,
        }
    lines.append("    end")

    # Connect: Flags -> Files -> Endpoints
    for ep in filtered_endpoints:
        path = ep["path"]
        f = ep.get("file", "")
        eid = sanitize_id(f"ep_{path}")
        fid = sanitize_id(f"file_{f}")

        # Connect File -> Endpoint
        if fid in node_index and eid in node_index:
            if node_index[eid]["status"] == "vulnerable":
                lines.append(f"    {fid} == \"exposes\" ==> {eid}")
                vulnerable_links.append(link_counter)
            else:
                lines.append(f"    {fid} -->|\"declares\"| {eid}")
            link_counter += 1

        # Connect Flag -> File
        for g in ep.get("guards", []):
            flag_id = sanitize_id(f"flag_{g}")
            if flag_id in node_index and fid in node_index:
                lines.append(f"    {flag_id} -->|\"governs\"| {fid}")
                link_counter += 1

    # Apply classes
    for nid, cls in node_classes.items():
        lines.append(f"    class {nid} {cls};")

    for link_idx in vulnerable_links:
        lines.append(f"    linkStyle {link_idx} stroke:#EC4899,stroke-width:3px;")

    mermaid_code = "\n".join(lines)
    return {
        "mermaid": mermaid_code,
        "meta": {
            "type": "attack_surface",
            "focus": focus,
            "category": category,
            "total_nodes": len(node_index),
            "endpoint_count": len(filtered_endpoints),
            "flag_count": len(relevant_flags),
        },
        "node_index": node_index,
    }


# ---------------------------------------------------------------------------
# 3. Constellation Mermaid Export (Cluster Overview)
# ---------------------------------------------------------------------------
def generate_constellation_mermaid() -> dict[str, Any]:
    """Generate high-level cluster overview Mermaid diagram for Constellation."""
    conn = get_connection()
    rows: list[dict[str, Any]] = []
    try:
        cur = conn.cursor()
        cur.execute("SELECT name, tags, states, owners FROM flag_snapshots ORDER BY feature_id ASC")
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    lines = ["flowchart TB"]
    lines.extend(_get_mermaid_style_classes())

    node_index: dict[str, dict[str, Any]] = {}
    node_classes: dict[str, str] = {}

    # Group flags by their primary tag
    clusters: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        try:
            tags = json.loads(r["tags"]) if r["tags"] else []
        except Exception:
            tags = []
        try:
            owners = json.loads(r["owners"]) if r["owners"] else []
        except Exception:
            owners = []

        primary_tag = "General"
        if tags:
            first = tags[0]
            primary_tag = str(first.get("label") if isinstance(first, dict) else first).capitalize()

        clusters.setdefault(primary_tag, []).append({
            "name": r["name"],
            "owners": owners,
            "tags": tags,
        })

    for tag, flags in clusters.items():
        cid = sanitize_id(f"cluster_{tag}")
        lines.append(f"    subgraph {cid} [\"{sanitize_label(tag)} Flags\"]")
        for f in flags:
            name = f["name"]
            nid = sanitize_id(f"flag_{name}")
            is_ownerless = not f["owners"] or len(f["owners"]) == 0
            is_payment = any("payment" in str(t).lower() for t in f["tags"])

            if is_ownerless:
                status = "ownerless"
                note = "ownerless"
            elif is_payment:
                status = "critical"
                note = "critical"
            else:
                status = "active"
                note = "standard"

            label = f"\"{sanitize_label(name)}<br/><small>{note}</small>\""
            lines.append(f"        {nid}[{label}]")
            node_classes[nid] = status
            node_index[nid] = {
                "kind": "flag",
                "flag": name,
                "cluster": tag,
                "status": status,
                "ownerless": is_ownerless,
            }
        lines.append("    end")

    # Inter-cluster architecture relationships for balanced 2D topology
    cluster_names = [sanitize_id(f"cluster_{t}") for t in clusters]
    if "cluster_Security" in cluster_names and "cluster_Payments" in cluster_names:
        lines.append("    cluster_Security -.->|\"guards\"| cluster_Payments")
    if "cluster_Payments" in cluster_names and "cluster_General" in cluster_names:
        lines.append("    cluster_Payments -.->|\"strict approval policy\"| cluster_General")
    elif "cluster_Payments" in cluster_names and len(cluster_names) > 1:
        other = next(c for c in cluster_names if c != "cluster_Payments")
        lines.append(f"    cluster_Payments -.->|\"strict approval policy\"| {other}")
    if "cluster_Ops" in cluster_names and "cluster_General" in cluster_names:
        lines.append("    cluster_Ops -.->|\"observability\"| cluster_General")
    if "cluster_Migration" in cluster_names and "cluster_Legacy" in cluster_names:
        lines.append("    cluster_Migration -.->|\"deprecates\"| cluster_Legacy")
    if "cluster_Experimentation" in cluster_names and "cluster_Ui" in cluster_names:
        lines.append("    cluster_Experimentation -.->|\"a/b variants\"| cluster_Ui")

    for nid, cls in node_classes.items():
        lines.append(f"    class {nid} {cls};")

    return {
        "mermaid": "\n".join(lines),
        "meta": {
            "type": "constellation_clusters",
            "total_clusters": len(clusters),
            "total_flags": len(node_index),
        },
        "node_index": node_index,
    }


# ---------------------------------------------------------------------------
# 4. Architecture Mermaid Export
# ---------------------------------------------------------------------------
def get_architecture_mermaid() -> dict[str, Any]:
    """Serve native docs/architecture.mmd diagram with metadata."""
    if not ARCH_FILE.exists():
        code = "flowchart TB\n    A[FlagAtlas Control Plane] --> B[Flagsmith OSS]"
    else:
        code = ARCH_FILE.read_text(encoding="utf-8").strip()

    return {
        "mermaid": code,
        "meta": {
            "type": "architecture",
            "source": "docs/architecture.mmd",
            "lines": len(code.splitlines()),
        },
        "node_index": {
            "UI": {"kind": "subgraph", "name": "FlagAtlas Web App"},
            "CORE": {"kind": "subgraph", "name": "FlagAtlas Backend"},
            "FS": {"kind": "subgraph", "name": "Self-hosted Flagsmith"},
            "AI": {"kind": "subgraph", "name": "Local AI"},
            "TARGET": {"kind": "subgraph", "name": "Local Sandbox"},
        },
    }


# ---------------------------------------------------------------------------
# API Route Handlers
# ---------------------------------------------------------------------------
@diagrams_router.get(
    "/api/flow/mermaid",
    dependencies=[Depends(require_self_flag("flagatlas_flow_routes"))],
)
def api_flow_mermaid(
    environment: str = Query("production"),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    return generate_flow_mermaid(environment=environment)


@diagrams_router.get(
    "/api/attack-surface/mermaid",
    dependencies=[Depends(require_self_flag("flagatlas_attack_graph"))],
)
def api_attack_surface_mermaid(
    focus: str | None = Query(None),
    category: str | None = Query(None),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    return generate_attack_surface_mermaid(focus=focus, category=category)


@diagrams_router.get(
    "/api/constellation/mermaid",
    dependencies=[Depends(require_self_flag("flagatlas_constellation_3d"))],
)
def api_constellation_mermaid(
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    return generate_constellation_mermaid()


@diagrams_router.get(
    "/api/architecture/mermaid",
)
def api_architecture_mermaid(
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    return get_architecture_mermaid()
