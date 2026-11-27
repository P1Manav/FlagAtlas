"""Incident Ingestion and AST + Temporal Flag Correlation Router."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth import get_current_user
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/incidents",
    tags=["incidents"],
    dependencies=[Depends(require_self_flag("flagatlas_incidents"))],
)

CORRELATION_DISCLAIMER = (
    "All suspect rankings represent statistical, AST-derived, and temporal correlations, not definitive causality. "
    "Correlation, not causation: flags changed in proximity to errors provide investigative leads for operators."
)


class IncidentIngestRequest(BaseModel):
    service: str | None = None
    endpoint: str | None = None
    status_code: int | None = None
    message: str | None = None
    timestamp: str | None = None
    environment: str = "production"


def _parse_ts(ts_str: str | None) -> datetime:
    if not ts_str:
        return datetime.now(timezone.utc)
    try:
        clean = ts_str.replace("Z", "+00:00")
        return datetime.fromisoformat(clean)
    except Exception:
        return datetime.now(timezone.utc)


@router.post("/ingest")
def ingest_incident(
    req: IncidentIngestRequest,
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Ingest application error event and correlate with suspect flags via AST route matching and temporal ledger changes."""
    if not req.service or not req.endpoint or not req.message:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fields 'service', 'endpoint', and 'message' are required",
        )

    ts = req.timestamp or datetime.now(timezone.utc).isoformat()
    incident_dt = _parse_ts(ts)

    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})

    # 1. Query ledger for recent flag modifications (Temporal Proximity)
    conn = get_connection()
    temporal_changes: dict[str, dict[str, Any]] = {}
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT flag_name, timestamp, event_type, details, environment
            FROM ledger
            WHERE flag_name IS NOT NULL
            ORDER BY seq DESC
            """
        )
        for r in cur.fetchall():
            fname = r["flag_name"]
            if fname not in temporal_changes:
                ch_dt = _parse_ts(r["timestamp"])
                delta_minutes = (incident_dt - ch_dt).total_seconds() / 60.0
                # Consider changes within +/- 60 minutes of incident
                if -5.0 <= delta_minutes <= 60.0:
                    try:
                        det = json.loads(r["details"])
                    except Exception:
                        det = {}
                    temporal_changes[fname] = {
                        "event_type": r["event_type"],
                        "timestamp": r["timestamp"],
                        "delta_minutes": round(delta_minutes, 1),
                        "environment": r["environment"],
                        "details": det,
                    }
    finally:
        conn.close()

    # 2. Correlate endpoint with flags checked on that path (AST Code Match)
    endpoint_clean = req.endpoint.rstrip("/")
    suspect_flags: list[dict[str, Any]] = []

    for fname, refs in flag_refs.items():
        matching_refs = [
            r for r in refs if r.get("route") and r["route"].rstrip("/") == endpoint_clean
        ]
        has_ast_match = bool(matching_refs)
        temporal_match = temporal_changes.get(fname)

        if not has_ast_match and not temporal_match:
            continue

        base_confidence = 0.50
        reasons = []

        if has_ast_match:
            base_confidence += 0.30
            reasons.append(f"AST match: Flag queried on failing endpoint '{req.endpoint}'")

        if temporal_match:
            delta = temporal_match["delta_minutes"]
            if delta <= 15.0:
                base_confidence += 0.25
                reasons.append(f"Temporal boost: Flag modified {delta}m before incident (event: {temporal_match['event_type']})")
            else:
                base_confidence += 0.15
                reasons.append(f"Temporal boost: Flag modified {delta}m prior to incident")

        final_conf = min(0.98, round(base_confidence, 2))
        ref0 = matching_refs[0] if matching_refs else None
        code_ref = (
            {
                "file": ref0["file"],
                "line": ref0["line"],
                "function": ref0["function"],
            }
            if ref0
            else None
        )

        suspect_flags.append(
            {
                "flag_name": fname,
                "confidence": final_conf,
                "score": final_conf,
                "correlation_strength": "critical" if final_conf >= 0.85 else ("high" if final_conf >= 0.70 else "medium"),
                "file": ref0["file"] if ref0 else None,
                "line": ref0["line"] if ref0 else None,
                "function": ref0["function"] if ref0 else None,
                "code_ref": code_ref,
                "correlation_note": " & ".join(reasons) if reasons else "no code match",
                "reason": " & ".join(reasons) if reasons else "no code match",
                "time_delta_seconds": int(round(temporal_match["delta_minutes"] * 60)) if temporal_match else 0,
                "temporal_change": temporal_match,
            }
        )

    # Sort suspect flags by correlation confidence descending
    suspect_flags.sort(key=lambda x: x["confidence"], reverse=True)

    rollback_proposal = None
    if suspect_flags:
        top_suspect = suspect_flags[0]["flag_name"]
        rollback_proposal = {
            "target_flag": top_suspect,
            "action_type": "rollback",
            "action_service_ready": True,
            "environment": req.environment,
            "recommended_action": f"Revert '{top_suspect}' via Action Service preview/approve/apply workflow",
            "reason": f"Flag has highest combined AST and temporal correlation with incident on '{req.endpoint}'",
        }

    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO incidents (timestamp, service, endpoint, status_code, message, flag_context, suspect_flags, rollback_proposal)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    req.service,
                    req.endpoint,
                    req.status_code or 500,
                    req.message,
                    json.dumps({"endpoint": req.endpoint, "environment": req.environment}),
                    json.dumps(suspect_flags),
                    json.dumps(rollback_proposal) if rollback_proposal else None,
                ),
            )
            incident_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    finally:
        conn.close()

    return {
        "status": "ingested",
        "incident_id": incident_id,
        "correlation_disclaimer": CORRELATION_DISCLAIMER,
        "suspect_flags": suspect_flags,
        "rollback_proposal": rollback_proposal,
    }


@router.get("")
def list_incidents(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """List ingested incidents, correlated suspect flags, and rollback proposals with AST and temporal scores."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM incidents ORDER BY id DESC LIMIT 50")
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    incidents: list[dict[str, Any]] = []
    for r in rows:
        try:
            suspects = json.loads(r["suspect_flags"]) if r.get("suspect_flags") else []
        except Exception:
            suspects = []
        try:
            rollback = json.loads(r["rollback_proposal"]) if r.get("rollback_proposal") else None
        except Exception:
            rollback = None

        for s in suspects:
            if "score" not in s:
                s["score"] = s.get("confidence", 0.5)
            if "reason" not in s:
                s["reason"] = s.get("correlation_note", "")

        incidents.append(
            {
                "id": r["id"],
                "title": f"{r['service']} error on {r['endpoint']}",
                "severity": "critical" if (r.get("status_code") or 500) >= 500 else "high",
                "status": "open",
                "timestamp": r["timestamp"],
                "started_at": r["timestamp"],
                "service": r["service"],
                "endpoint": r["endpoint"],
                "affected_endpoint": r["endpoint"],
                "status_code": r["status_code"],
                "error_count": 1,
                "message": r["message"],
                "suspect_flags": suspects,
                "correlation_disclaimer": CORRELATION_DISCLAIMER,
                "rollback_proposal": rollback,
            }
        )

    return {
        "incidents": incidents,
        "items": incidents,
        "results": incidents,
        "total": len(incidents),
        "correlation_model": "ast_and_temporal",
    }
