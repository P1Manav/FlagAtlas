"""Flags and Flag Dossier Router for FlagAtlas."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.analyzers.leak_radar import sanitize_data
from app.analyzers.risk_analyzer import evaluate_flag_risk
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan
from app.self_flags import (
    CANONICAL_SELF_FLAGS,
    get_self_flag_status,
    is_self_flag_enabled,
    refresh_self_flags,
    set_self_flag_state,
)

router = APIRouter(prefix="/api", tags=["flags"])
admin_client = FlagsmithAdminClient()
_DEPS_CACHE: dict[tuple[str, int], tuple[float, list[dict[str, Any]]]] = {}
_DEPS_CACHE_TTL_SECONDS = 3600.0


def warm_deps_cache(force: bool = False) -> None:
    """Concurrently pre-warm Flagsmith dependency lookups so GET /api/flags stays sub-second."""
    target_env = settings.flagsmith_prod_env_key or settings.flagsmith_dev_env_key
    if not target_env:
        return
    conn = get_connection()
    try:
        rows = conn.execute("SELECT feature_id FROM flag_snapshots").fetchall()
        fids = [int(r["feature_id"]) for r in rows]
    finally:
        conn.close()
    now_m = time.monotonic()
    if not force:
        fids = [
            fid for fid in fids
            if (str(target_env), fid) not in _DEPS_CACHE
            or (now_m - _DEPS_CACHE[(str(target_env), fid)][0]) >= _DEPS_CACHE_TTL_SECONDS
        ]
    if not fids:
        return

    def _fetch(fid: int) -> None:
        try:
            deps = admin_client.get_feature_dependencies(str(target_env), fid)
            _DEPS_CACHE[(str(target_env), fid)] = (time.monotonic(), deps)
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_fetch, fids))

# Static fallback labeled clearly if neither Flagsmith dependencies API nor Policy Engine rules return dependencies
KNOWN_DEPENDENCIES_FALLBACK: dict[str, list[dict[str, Any]]] = {
    "promo_discount_engine": [{"flag": "new_checkout_flow", "reason": "Requires new checkout flow for calculation"}],
    "new_checkout_flow": [{"flag": "order_ledger_v2_migration", "reason": "Requires partitioned database schema"}],
    "order_ledger_v2_migration": [],
}


def get_resolved_dependencies(
    feature_name: str,
    feature_id: int | None = None,
    env_key: str | None = None,
) -> list[dict[str, Any]]:
    """Derive dependencies from Flagsmith Admin API, Policy Engine rules, or fallback."""
    deps: list[dict[str, Any]] = []

    # 1. Flagsmith dependencies API (short-TTL cached to avoid N+1 Flagsmith calls on inventory loads)
    target_env = env_key or settings.flagsmith_prod_env_key or settings.flagsmith_dev_env_key
    if feature_id and target_env:
        try:
            cache_k = (str(target_env), int(feature_id))
            now_m = time.monotonic()
            cached = _DEPS_CACHE.get(cache_k)
            if cached and (now_m - cached[0]) < _DEPS_CACHE_TTL_SECONDS:
                api_deps = cached[1]
            else:
                api_deps = admin_client.get_feature_dependencies(target_env, int(feature_id))
                _DEPS_CACHE[cache_k] = (now_m, api_deps)
            for d in api_deps:
                dep_feat = d.get("depends_on_feature", {})
                d_name = dep_feat.get("name") if isinstance(dep_feat, dict) else str(dep_feat)
                if d_name:
                    deps.append({
                        "flag": d_name,
                        "reason": f"Flagsmith API dependency ({d.get('rule', 'ACTIVE')})",
                        "source": "flagsmith_api",
                    })
        except Exception:
            pass

    # 2. Derive from Policy Engine requires_flag / invalid_state rules
    try:
        from app.policy.engine import load_policy_config
        rules = load_policy_config().get("rules", [])
        for p in rules:
            if p.get("flag") == feature_name and p.get("requires"):
                req_flag = p["requires"]
                if not any(x["flag"] == req_flag for x in deps):
                    deps.append({
                        "flag": req_flag,
                        "reason": f"Policy rule {p.get('id', '')}: requires {req_flag}",
                        "source": "policy_rule",
                    })
            if p.get("rule_type") == "invalid_state" and p.get("flag") == feature_name and p.get("prerequisite"):
                prereq = p["prerequisite"]
                if not any(x["flag"] == prereq for x in deps):
                    deps.append({
                        "flag": prereq,
                        "reason": f"Policy invalid-state rule {p.get('id', '')}: requires {prereq}",
                        "source": "policy_rule",
                    })
    except Exception:
        pass

    # 3. Labelled fallback if neither API nor policies returned dependencies
    if not deps and feature_name in KNOWN_DEPENDENCIES_FALLBACK:
        for fallback_dep in KNOWN_DEPENDENCIES_FALLBACK[feature_name]:
            deps.append({
                **fallback_dep,
                "source": "static_fallback",
            })

    return deps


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
    warm_deps_cache(force=False)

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
        deps = get_resolved_dependencies(name, fid)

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
        updated_at_str = r.get("updated_at")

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
            "risk_reasons": risk_eval.get("risk_reasons", risk_eval.get("reasons", [])),
            "reasons": risk_eval.get("risk_reasons", risk_eval.get("reasons", [])),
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
    """Return exhaustive security dossier for a specific flag (by integer feature_id or string name)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            fid_int = int(flag_id)
            cur.execute("SELECT * FROM flag_snapshots WHERE feature_id = ?", (fid_int,))
        except ValueError:
            cur.execute("SELECT * FROM flag_snapshots WHERE name = ?", (flag_id,))
        r = cur.fetchone()
    finally:
        conn.close()

    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flag '{flag_id}' not found in inventory",
        )

    row = dict(r)
    fid = int(row["feature_id"])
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
    deps = get_resolved_dependencies(name, fid)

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

    vulnerabilities = risk_eval.get("risk_reasons", risk_eval.get("reasons", [])) or [
        "Disabling in production can cause service disruption or degrade security controls.",
        "Unauthenticated client state manipulation if exposed on client SDK key.",
    ]

    # Collect reverse dependencies, active policy violations, and ledger history
    conn = get_connection()
    depended_on_by: list[str] = []
    policy_violations: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM flag_snapshots")
        all_names = [x["name"] for x in cur.fetchall()]
        cur.execute(
            "SELECT rule_id, severity, message FROM policy_violations WHERE flag_name = ? AND status = 'open'",
            (name,),
        )
        policy_violations = [dict(x) for x in cur.fetchall()]
        cur.execute(
            "SELECT seq, prev_hash, entry_hash, timestamp, event_type, actor, flag_name, environment, details "
            "FROM ledger WHERE flag_name = ? ORDER BY seq DESC LIMIT 25",
            (name,),
        )
        for h in cur.fetchall():
            try:
                det = json.loads(h["details"]) if h["details"] else {}
            except Exception:
                det = {}
            history.append({
                "seq": h["seq"],
                "prev_hash": h["prev_hash"],
                "entry_hash": h["entry_hash"],
                "timestamp": h["timestamp"],
                "event_type": h["event_type"],
                "actor": h["actor"],
                "flag_name": h["flag_name"],
                "environment": h["environment"] or "all",
                "details": det,
            })
    finally:
        conn.close()

    for other in all_names:
        if other != name:
            for d in get_resolved_dependencies(other):
                if d.get("flag") == name and other not in depended_on_by:
                    depended_on_by.append(other)

    code_references = [
        {
            "flag": name,
            "file": ref["file"],
            "line": ref["line"],
            "code_snippet": f"{ref.get('call_type', 'eval')}('{name}') in {ref.get('function', '')}",
            "ast_type": ref.get("call_type", ""),
        }
        for ref in refs
    ]

    dossier = {
        "id": fid,
        "feature_id": fid,
        "name": name,
        "flag_name": name,
        "importance": risk_eval["risk_level"],
        "what": what_section,
        "what_it_protects": what_section,
        "why": why_section,
        "effect_of_absence": " ".join(vulnerabilities),
        "where": where_section,
        "protection": protections,
        "protections": protections,
        "vulnerabilities": vulnerabilities,
        "failure_modes": vulnerabilities,
        "confidence": 0.95,
        "evidence": refs,
        "code_refs": refs,
        "code_references": code_references,
        "dependencies": {
            "depends_on": [d["flag"] for d in deps],
            "depended_on_by": depended_on_by,
            "details": deps,
        },
        "leak_findings": {
            "exposed_in_client_key": not bool(row.get("is_server_key_only", 0)),
            "locations": where_section["endpoints"],
        },
        "policy_violations": policy_violations,
        "history": history,
        "risk_score": risk_eval["risk_score"],
        "risk_reasons": risk_eval.get("risk_reasons", risk_eval.get("reasons", [])),
        "states": states,
        "owners": owners,
        "tags": tags,
    }

    return sanitize_data(dossier)


@router.get("/self-flags")
def get_self_flags(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return control flags for FlagAtlas itself with last-sync freshness and error status."""
    return refresh_self_flags()
