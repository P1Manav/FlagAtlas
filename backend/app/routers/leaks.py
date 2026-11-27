"""Leak Radar Router: Credentials, PII, and Unreleased Denylist Findings."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.leak_radar import (
    check_denylist,
    mask_secret,
    sanitize_data,
    scan_for_leaks,
)
from app.auth import get_current_user
from app.config import WORKSPACE_ROOT
from app.db.session import get_connection
from app.scanner.code_scanner import get_scan_roots
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/leaks",
    tags=["leaks"],
    dependencies=[Depends(require_self_flag("flagatlas_leak_radar"))],
)


@router.get("")
def get_leaks(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Scan flag values, descriptions, and demo-shop sources for secrets, PII, and unreleased codenames."""
    findings: list[dict[str, Any]] = []
    exposure_map: dict[str, dict[str, Any]] = {}

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots")
        flags = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    for f in flags:
        name = f["name"]
        desc = f.get("description") or ""
        server_only = bool(f.get("is_server_key_only", 0))
        client_visible = not server_only

        try:
            states = json.loads(f["states"]) if f.get("states") else {}
        except Exception:
            states = {}

        exposure_map[name] = {
            "client_visible": client_visible,
            "is_server_key_only": server_only,
            "environments": list(states.keys()),
            "states": states,
        }

        # Scan description
        if desc:
            d_leaks = scan_for_leaks(desc, context_label=f"flag:{name}:description")
            for dl in d_leaks:
                dl["flag_name"] = name
                dl["environment"] = "all"
                dl["key_type"] = "client" if client_visible else "server"
                dl["remediation"] = f"Remove secret/PII from '{name}' description via Flagsmith or Action Service."
            findings.extend(d_leaks)

        # Scan state values
        for env_name, st in states.items():
            val_str = str(st.get("feature_state_value") or "")
            if val_str:
                v_leaks = scan_for_leaks(val_str, context_label=f"flag:{name}:{env_name}:value")
                for vl in v_leaks:
                    vl["flag_name"] = name
                    vl["environment"] = env_name
                    vl["client_exposed"] = client_visible
                    vl["key_type"] = "client" if client_visible else "server"
                    vl["endpoint"] = "/api/flags/client" if client_visible else None
                    vl["remediation"] = f"Scrub credential/PII from '{name}' in {env_name} via Action Service."
                    findings.append(vl)

        # Scan denylist
        dl_matches = check_denylist(name, desc)
        for dlm in dl_matches:
            findings.append(
                {
                    "category": "denylist",
                    "type": "unreleased_codename",
                    "flag_name": name,
                    "environment": "multiple",
                    "key_type": "client" if client_visible else "server",
                    "endpoint": "/api/flags/client" if client_visible else None,
                    "matched": dlm["matched"],
                    "masked_value": dlm["matched"],
                    "preview": dlm["matched"],
                    "context": f"flag:{name}",
                    "severity": "high",
                    "description": f"Flag references unreleased codename '{dlm['matched']}' from policies/denylist.txt",
                    "remediation": f"Disable or rename unreleased codename flag '{name}' via Action Service.",
                }
            )

    # Also scan configured source files for leaked secrets/PII comments if any
    for root_name, root_path in get_scan_roots():
        if root_path.exists():
            for pyfile in root_path.glob("*.py"):
                try:
                    content = pyfile.read_text(encoding="utf-8", errors="replace")
                    file_leaks = scan_for_leaks(content, context_label=f"code:{root_name}/{pyfile.name}")
                    findings.extend(file_leaks)
                except Exception:
                    pass

    # Ensure every finding has masked_value, preview, value fields properly masked
    for item in findings:
        matched = str(item.get("matched", ""))
        item["masked_value"] = matched
        item["preview"] = matched
        item["value"] = matched

    clean_findings = sanitize_data(findings)
    clean_exposure = sanitize_data(exposure_map)

    return {
        "findings": clean_findings,
        "leaks": clean_findings,
        "items": clean_findings,
        "exposure_map": clean_exposure,
        "exposure": clean_exposure,
        "summary": {
            "client_key_leaks": sum(1 for x in clean_findings if x.get("key_type") == "client"),
            "endpoint_exposures": sum(1 for x in clean_findings if x.get("endpoint")),
            "total_findings": len(clean_findings),
        },
        "total_findings": len(clean_findings),
    }
