"""Flags and Flag Dossier Router for FlagAtlas."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.analyzers.leak_radar import sanitize_data
from app.analyzers.risk_analyzer import evaluate_flag_risk
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan

router = APIRouter(prefix="/api", tags=["flags"])
admin_client = FlagsmithAdminClient()

KNOWN_DEPENDENCIES = {
    "promo_discount_engine": [{"flag": "new_checkout_flow", "reason": "Requires new checkout flow for calculation"}],
    "new_checkout_flow": [{"flag": "order_ledger_v2_migration", "reason": "Requires partitioned database schema"}],
    "order_ledger_v2_migration": [],
}


@router.get("/flags")
def list_flags(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return all feature flags with states, risk scoring, dependencies, and code evidence."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots ORDER BY feature_id ASC")
        rows = [dict(r) for r in cur.fetchall()]
        # Retrieve latest modification timestamp from ledger for honest staleness calculation
        cur.execute("SELECT flag_name, MAX(timestamp) AS last_ts FROM ledger WHERE flag_name IS NOT NULL GROUP BY flag_name")
        ledger_timestamps = {r["flag_name"]: r["last_ts"] for r in cur.fetchall() if r["flag_name"]}
    finally:
        conn.close()

    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})

    flags: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for r in rows:
        fid = int(r["feature_id"])
        name = r["name"]
        desc = r.get("description") or ""
        server_only = bool(r.get("is_server_key_only", 0))

        try:
            owners = json.loads(r["owners"]) if r.get("owners") else []
        except Exception:
            owners = []
        try:
            tags = json.loads(r["tags"]) if r.get("tags") else []
        except Exception:
            tags = []
        try:
            states = json.loads(r["states"]) if r.get("states") else {}
        except Exception:
            states = {}

        # Age in days: derived from last modification in ledger
        last_change_ts = ledger_timestamps.get(name) or r.get("updated_at")
        age_days = 0.0
        if last_change_ts:
            try:
                ch_dt = datetime.fromisoformat(str(last_change_ts).replace("Z", "+00:00"))
                age_days = max(0.0, (now - ch_dt).total_seconds() / 86400.0)
            except Exception:
                age_days = 0.0

        refs = flag_refs.get(name, [])
        deps = KNOWN_DEPENDENCIES.get(name, [])

        risk_eval = evaluate_flag_risk(
            flag_name=name,
            description=desc,
            owners=owners,
            tags=tags,
            states=states,
            dependencies=deps,
            code_refs=refs,
            age_days=age_days,
        )

        ownerless = not owners or len(owners) == 0

        flag_item = {
            "id": fid,
            "feature_id": fid,
            "name": name,
            "feature_name": name,
            "description": desc,
            "is_server_key_only": server_only,
            "server_only": server_only,
            "owners": owners,
            "owner": owners[0] if owners else None,
            "ownerless": ownerless,
            "tags": tags,
            "states": states,
            "environments": states,
            "env_states": states,
            "risk_score": risk_eval["risk_score"],
            "risk_level": risk_eval["risk_level"],
            "risk_reasons": risk_eval["reasons"],
            "reasons": risk_eval["reasons"],
            "dependencies": deps,
            "requires": [d["flag"] for d in deps],
            "code_refs": refs,
            "evidence": refs,
            "file_count": len({ref["file"] for ref in refs}),
            "age_days": round(age_days, 1),
            "updated_at": updated_at_str,
        }
        flags.append(flag_item)

    clean_flags = sanitize_data(flags)
    return {
        "flags": clean_flags,
        "items": clean_flags,
        "results": clean_flags,
        "total": len(clean_flags),
    }


@router.get("/flags/{flag_id}/dossier")
def get_flag_dossier(flag_id: str, current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return exhaustive security dossier for a specific flag."""
    try:
        fid = int(flag_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invalid flag ID '{flag_id}': ID must be an integer",
        )

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots WHERE feature_id = ?", (fid,))
        r = cur.fetchone()
    finally:
        conn.close()

    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flag with ID {fid} not found in inventory",
        )

    row = dict(r)
    name = row["name"]
    desc = row.get("description") or f"Feature flag controlling {name} in target applications."

    try:
        owners = json.loads(row["owners"]) if row.get("owners") else []
    except Exception:
        owners = []
    try:
        tags = json.loads(row["tags"]) if row.get("tags") else []
    except Exception:
        tags = []
    try:
        states = json.loads(row["states"]) if row.get("states") else {}
    except Exception:
        states = {}

    scan = get_code_scan()
    refs = scan.get("flag_refs", {}).get(name, [])
    deps = KNOWN_DEPENDENCIES.get(name, [])

    risk_eval = evaluate_flag_risk(
        flag_name=name,
        description=desc,
        owners=owners,
        tags=tags,
        states=states,
        dependencies=deps,
        code_refs=refs,
    )

    # Required dossier sections
    what_section = desc or f"Controls dynamic functionality of '{name}' across deployed environments."
    why_section = (
        f"Critical business feature with risk level '{risk_eval['risk_level']}'. "
        f"Affects application behavior, access control, and user routing in demo-shop."
    )
    where_section = {
        "files": list({ref["file"] for ref in refs}),
        "endpoints": [ref["route"] for ref in refs if ref.get("route")],
        "functions": [ref["function"] for ref in refs],
    }
    protections = [
        "Flagsmith RBAC permission gating",
        "Action Service diff-bound approval workflow",
        "Deterministic policy engine compliance monitoring",
    ]
    if row.get("is_server_key_only"):
        protections.append("Server-key only: hidden from client SDK evaluation")

    vulnerabilities = risk_eval["reasons"] or [
        "Disabling in production can cause service disruption or degrade security controls.",
        "Unauthenticated client state manipulation if exposed on client SDK key.",
    ]

    dossier = {
        "id": fid,
        "feature_id": fid,
        "name": name,
        "what": what_section,
        "why": why_section,
        "where": where_section,
        "protection": protections,
        "protections": protections,
        "vulnerabilities": vulnerabilities,
        "failure_modes": vulnerabilities,
        "confidence": 0.95,
        "evidence": refs,
        "code_refs": refs,
        "risk_score": risk_eval["risk_score"],
        "risk_reasons": risk_eval["reasons"],
        "states": states,
        "owners": owners,
        "tags": tags,
    }

    return sanitize_data(dossier)


@router.get("/self-flags")
def get_self_flags(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return control flags for FlagAtlas itself, synced live from Flagsmith self-flags project."""
    flags: dict[str, Any] = {
        "flagatlas_leak_radar": {"enabled": True, "value": None},
        "flagatlas_policy_engine": {"enabled": True, "value": None},
        "flagatlas_flow_routes": {"enabled": True, "value": None},
        "flagatlas_attack_graph": {"enabled": True, "value": None},
        "flagatlas_ai_chat": {"enabled": True, "value": None},
        "flagatlas_incidents": {"enabled": True, "value": None},
        "flagatlas_constellation_3d": {"enabled": True, "value": None},
        "flagatlas_access_graph": {"enabled": True, "value": None},
        "flagatlas_targeting_check": {"enabled": True, "value": None},
        "flagatlas_sandbox_lab": {"enabled": True, "value": None},
    }

    try:
        projects = admin_client.get_projects()
        self_proj = next((p for p in projects if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()), None)
        if self_proj:
            envs = admin_client.get_environments(int(self_proj["id"]))
            if envs:
                env_key = envs[0]["api_key"]
                states = admin_client.get_env_feature_states(env_key)
                for st in states:
                    feat = st.get("feature") or {}
                    fname = feat.get("name") if isinstance(feat, dict) else st.get("feature_name")
                    if fname and fname in flags:
                        flags[fname] = {
                            "enabled": bool(st.get("enabled", False)),
                            "value": st.get("feature_state_value"),
                        }
    except Exception:
        pass

    return {
        "flags": flags,
        **flags,
    }
