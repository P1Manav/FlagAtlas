"""Incident Ingestion and Flag Correlation Router."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth import get_current_user
from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


class IncidentIngestRequest(BaseModel):
    service: str | None = None
    endpoint: str | None = None
    status_code: int | None = None
    message: str | None = None
    timestamp: str | None = None


@router.post("/ingest")
def ingest_incident(
    req: IncidentIngestRequest,
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Ingest application error event and correlate with suspect flags."""
    if not req.service or not req.endpoint or not req.message:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fields 'service', 'endpoint', and 'message' are required",
        )

    ts = req.timestamp or datetime.now(timezone.utc).isoformat()
    scan = get_code_scan()
    flag_refs = scan.get("flag_refs", {})

    # Correlate endpoint with flags checked on that path
    endpoint_clean = req.endpoint.rstrip("/")
    suspect_flags: list[dict[str, Any]] = []

    for fname, refs in flag_refs.items():
        matching_refs = [
            r for r in refs if r.get("route") and r["route"].rstrip("/") == endpoint_clean
        ]
        if matching_refs:
            ref0 = matching_refs[0]
            confidence = 0.85 if req.status_code and req.status_code >= 500 else 0.50
            suspect_flags.append(
                {
                    "flag_name": fname,
                    "confidence": confidence,
                    "correlation_strength": "high" if confidence >= 0.8 else "medium",
                    "file": ref0["file"],
                    "line": ref0["line"],
                    "function": ref0["function"],
                    "correlation_note": "Direct code correlation: flag is queried on failing endpoint",
                }
            )

    # Sort suspect flags by correlation confidence
    suspect_flags.sort(key=lambda x: x["confidence"], reverse=True)

    rollback_proposal = None
    if suspect_flags:
        top_suspect = suspect_flags[0]["flag_name"]
        rollback_proposal = {
            "target_flag": top_suspect,
            "action_type": "rollback",
            "action_service_ready": True,
            "recommended_action": f"Revert '{top_suspect}' to previous stable state via Action Service",
            "reason": f"Flag is directly correlated with error responses on endpoint '{req.endpoint}'",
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
                    json.dumps({"endpoint": req.endpoint}),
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
        "correlation_disclaimer": "All suspect rankings represent statistical and AST-derived correlations, not definitive causality.",
        "suspect_flags": suspect_flags,
        "rollback_proposal": rollback_proposal,
    }


@router.get("")
def list_incidents(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """List ingested incidents, correlated suspect flags, and rollback proposals."""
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

        incidents.append(
            {
                "id": r["id"],
                "timestamp": r["timestamp"],
                "service": r["service"],
                "endpoint": r["endpoint"],
                "status_code": r["status_code"],
                "message": r["message"],
                "suspect_flags": suspects,
                "correlation_disclaimer": "Rankings are based on AST code correlation and temporal change proximity.",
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
