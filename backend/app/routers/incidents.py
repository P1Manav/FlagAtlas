"""Incident Ingestion and AST + Temporal Flag Correlation Router."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.auth import decode_access_token, get_current_user
from app.config import settings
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

security_bearer = HTTPBearer(auto_error=False)

_INGEST_RATE_LIMITS: dict[str, list[float]] = {}
_RATE_LIMIT_WINDOW = 60.0
_RATE_LIMIT_MAX = 60


def _get_ingest_auth(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
) -> str:
    """Authenticate error ingest requests via Bearer JWT, API token, or custom header."""
    # Size check: maximum 64KB payload
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 65536:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Payload size exceeds 64KB limit",
        )

    # Rate limiting check (sliding window per client IP)
    client_ip = request.client.host if request.client else "unknown"
    now_mono = time.monotonic()
    history = _INGEST_RATE_LIMITS.setdefault(client_ip, [])
    # Evict timestamps older than window
    cutoff = now_mono - _RATE_LIMIT_WINDOW
    _INGEST_RATE_LIMITS[client_ip] = [t for t in history if t > cutoff]
    if len(_INGEST_RATE_LIMITS[client_ip]) >= _RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: maximum {_RATE_LIMIT_MAX} ingest requests per minute",
        )
    _INGEST_RATE_LIMITS[client_ip].append(now_mono)

    configured_key = (settings.flagatlas_ingest_key or "").strip()

    # 1. Bearer Token
    if bearer and bearer.credentials:
        token = bearer.credentials.strip()
        if configured_key and token == configured_key:
            return "service_client"
        if token in (settings.flagatlas_jwt_secret, settings.flagsmith_webhook_secret):
            return "service_client"
        try:
            payload = decode_access_token(token)
            return str(payload.get("sub") or payload.get("username") or "user")
        except HTTPException:
            pass

    # 2. X-FlagAtlas-Ingest-Key / X-FlagAtlas-Token Header
    ingest_header = request.headers.get("X-FlagAtlas-Ingest-Key") or request.headers.get("X-FlagAtlas-Token")
    if ingest_header:
        clean = ingest_header.strip()
        if configured_key and clean == configured_key:
            return "ingest_key_client"
        if not configured_key and clean in (settings.flagatlas_jwt_secret, settings.flagsmith_webhook_secret, "flagatlas-demo-token"):
            return "ingest_key_client"

    # 3. Cookie session fallback
    if "access_token" in request.cookies:
        try:
            payload = decode_access_token(request.cookies["access_token"].strip())
            return str(payload.get("sub") or payload.get("username") or "cookie_user")
        except HTTPException:
            pass

    # 4. Dev mode localhost convenience (ONLY permitted if FLAGATLAS_INGEST_KEY is NOT set)
    client_host = request.client.host if request.client else ""
    if not configured_key and settings.flagatlas_env.lower() in ("dev", "development") and client_host in ("127.0.0.1", "localhost", "::1"):
        return "localhost_dev"

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required: provide 'Authorization: Bearer <token>' or 'X-FlagAtlas-Ingest-Key' header",
        headers={"WWW-Authenticate": "Bearer"},
    )


class IncidentIngestRequest(BaseModel):
    service: str = Field(..., min_length=1, max_length=128)
    endpoint: str = Field(..., min_length=1, max_length=512)
    status_code: int = Field(500, ge=100, le=599)
    message: str = Field(..., min_length=1, max_length=4096)
    timestamp: str | None = Field(None, max_length=64)
    environment: str = Field("production", max_length=64)


def _parse_ts(ts_str: str | float | int | None) -> datetime:
    if ts_str is None:
        return datetime.now(timezone.utc)
    if isinstance(ts_str, (int, float)):
        return datetime.fromtimestamp(ts_str, tz=timezone.utc)
    try:
        clean = str(ts_str).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc)


def _parse_bucket_seconds(bucket_val: str | int | None) -> int:
    """Parse bucket strings ('1m', '5m', '10m', '1h', '60s') into integer seconds."""
    if not bucket_val:
        return 60
    b_str = str(bucket_val).strip().lower()
    try:
        if b_str.endswith("m"):
            return max(10, int(b_str[:-1]) * 60)
        if b_str.endswith("s"):
            return max(10, int(b_str[:-1]))
        if b_str.endswith("h"):
            return max(10, int(b_str[:-1]) * 3600)
        return max(10, int(b_str))
    except ValueError:
        return 60


@router.post("/ingest")
def ingest_incident(
    req: IncidentIngestRequest,
    current_user: str = Depends(_get_ingest_auth),
) -> dict[str, Any]:
    """Ingest application error event and correlate with suspect flags via AST route matching and temporal ledger changes."""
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
                    req.status_code,
                    req.message,
                    json.dumps({"endpoint": req.endpoint, "environment": req.environment, "ingested_by": current_user}),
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
                "id": str(r["id"]),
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


@router.get("/timeline")
def get_incident_timeline(
    from_time: str | None = Query(None, alias="from"),
    to_time: str | None = Query(None, alias="to"),
    bucket: str | int = Query("1m"),
    env: str | None = Query(None),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Return unified time-series buckets combining error counts, ledger flag changes, and policy violations on one time axis."""
    bucket_sec = _parse_bucket_seconds(bucket)
    target_env = (env or "").strip().lower()

    conn = get_connection()
    try:
        cur = conn.cursor()

        # 1. Fetch incidents
        cur.execute("SELECT id, timestamp, service, endpoint, status_code, message, suspect_flags, rollback_proposal FROM incidents ORDER BY timestamp ASC")
        inc_rows = [dict(r) for r in cur.fetchall()]

        # 2. Fetch ledger changes
        ledger_query = "SELECT seq, timestamp, event_type, flag_name, environment, actor, details FROM ledger WHERE flag_name IS NOT NULL"
        params: list[Any] = []
        if target_env and target_env not in ("all", "multiple"):
            ledger_query += " AND (LOWER(environment) = ? OR LOWER(environment) IN ('multiple', 'all') OR environment IS NULL)"
            params.append(target_env)
        ledger_query += " ORDER BY seq ASC"
        cur.execute(ledger_query, tuple(params))
        ledger_rows = [dict(r) for r in cur.fetchall()]

        # 3. Fetch policy violations
        viol_query = "SELECT id, rule_id, rule_name, severity, flag_name, environment, message, first_seen, last_seen, auto_reverted FROM policy_violations"
        viol_params: list[Any] = []
        if target_env and target_env not in ("all", "multiple"):
            viol_query += " WHERE LOWER(environment) = ? OR LOWER(environment) IN ('multiple', 'all')"
            viol_params.append(target_env)
        viol_query += " ORDER BY first_seen ASC"
        cur.execute(viol_query, tuple(viol_params))
        viol_rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    # Parse and index events
    parsed_incidents: list[dict[str, Any]] = []
    all_timestamps: list[datetime] = []

    for r in inc_rows:
        dt = _parse_ts(r["timestamp"])
        all_timestamps.append(dt)
        try:
            suspects = json.loads(r["suspect_flags"]) if r.get("suspect_flags") else []
        except Exception:
            suspects = []
        try:
            rollback = json.loads(r["rollback_proposal"]) if r.get("rollback_proposal") else None
        except Exception:
            rollback = None

        parsed_incidents.append(
            {
                "id": str(r["id"]),
                "dt": dt,
                "timestamp": r["timestamp"],
                "service": r["service"],
                "endpoint": r["endpoint"],
                "affected_endpoint": r["endpoint"],
                "status_code": r["status_code"],
                "message": r["message"],
                "suspect_flags": suspects,
                "rollback_proposal": rollback,
            }
        )

    parsed_ledger: list[dict[str, Any]] = []
    for r in ledger_rows:
        dt = _parse_ts(r["timestamp"])
        all_timestamps.append(dt)
        try:
            det = json.loads(r["details"]) if r.get("details") else {}
        except Exception:
            det = {}
        parsed_ledger.append(
            {
                "seq": r["seq"],
                "dt": dt,
                "timestamp": r["timestamp"],
                "flag_name": r["flag_name"],
                "event_type": r["event_type"],
                "actor": r["actor"],
                "environment": r["environment"],
                "details": det,
            }
        )

    parsed_violations: list[dict[str, Any]] = []
    for r in viol_rows:
        dt = _parse_ts(r["first_seen"])
        all_timestamps.append(dt)
        parsed_violations.append(
            {
                "id": r["id"],
                "dt": dt,
                "timestamp": r["first_seen"],
                "rule_id": r["rule_id"],
                "rule_name": r["rule_name"],
                "severity": r["severity"],
                "flag_name": r["flag_name"],
                "environment": r["environment"],
                "message": r["message"],
                "auto_reverted": bool(r.get("auto_reverted", 0)),
            }
        )

    # Determine time window
    now_utc = datetime.now(timezone.utc)
    if from_time:
        start_dt = _parse_ts(from_time)
    elif all_timestamps:
        start_dt = min(all_timestamps) - timedelta(seconds=bucket_sec)
    else:
        start_dt = now_utc - timedelta(hours=1)

    if to_time:
        end_dt = _parse_ts(to_time)
    elif all_timestamps:
        end_dt = max(max(all_timestamps) + timedelta(seconds=bucket_sec), start_dt + timedelta(seconds=bucket_sec * 5))
    else:
        end_dt = now_utc

    if end_dt <= start_dt:
        end_dt = start_dt + timedelta(seconds=bucket_sec * 5)

    # Guard against too many buckets: cap at 300
    total_seconds = (end_dt - start_dt).total_seconds()
    if total_seconds / bucket_sec > 300:
        bucket_sec = max(60, int(total_seconds / 200))

    start_epoch = int(start_dt.timestamp()) // bucket_sec * bucket_sec
    end_epoch = (int(end_dt.timestamp()) // bucket_sec + 1) * bucket_sec

    # Construct buckets
    buckets: list[dict[str, Any]] = []
    b_idx = 0
    cur_epoch = start_epoch

    while cur_epoch < end_epoch:
        b_start = datetime.fromtimestamp(cur_epoch, tz=timezone.utc)
        b_end = datetime.fromtimestamp(cur_epoch + bucket_sec, tz=timezone.utc)

        # Incidents in bucket
        b_incidents = [
            inc for inc in parsed_incidents if b_start <= inc["dt"] < b_end
        ]
        # Ledger changes in bucket
        b_changes = [
            ch for ch in parsed_ledger if b_start <= ch["dt"] < b_end
        ]
        # Violations in bucket
        b_viols = [
            v for v in parsed_violations if b_start <= v["dt"] < b_end
        ]

        marker_label = ""
        if b_changes:
            marker_label = f"Flag: {b_changes[0]['flag_name']}"
        elif b_viols:
            marker_label = f"Policy: {b_viols[0]['rule_id']}"

        time_label = b_start.strftime("%H:%M:%S") if total_seconds <= 7200 else b_start.strftime("%H:%M")

        buckets.append(
            {
                "bucket_index": b_idx,
                "timestamp": b_start.isoformat(),
                "time_label": time_label,
                "error_count": len(b_incidents),
                "flag_change_count": len(b_changes),
                "policy_violation_count": len(b_viols),
                "has_flag_change": len(b_changes) > 0,
                "has_violation": len(b_viols) > 0,
                "has_error": len(b_incidents) > 0,
                "marker_label": marker_label,
                "incident_ids": [int(inc["id"]) for inc in b_incidents if inc["id"].isdigit()],
                "incidents": [
                    {
                        "id": inc["id"],
                        "timestamp": inc["timestamp"],
                        "service": inc["service"],
                        "endpoint": inc["endpoint"],
                        "affected_endpoint": inc["affected_endpoint"],
                        "status_code": inc["status_code"],
                        "message": inc["message"],
                        "suspect_flags": inc["suspect_flags"],
                        "rollback_proposal": inc["rollback_proposal"],
                    }
                    for inc in b_incidents
                ],
                "flag_changes": [
                    {
                        "seq": ch["seq"],
                        "flag_name": ch["flag_name"],
                        "event_type": ch["event_type"],
                        "timestamp": ch["timestamp"],
                        "actor": ch["actor"],
                        "environment": ch["environment"],
                        "details": ch["details"],
                    }
                    for ch in b_changes
                ],
                "policy_violations": [
                    {
                        "id": v["id"],
                        "rule_id": v["rule_id"],
                        "rule_name": v["rule_name"],
                        "flag_name": v["flag_name"],
                        "severity": v["severity"],
                        "message": v["message"],
                        "auto_reverted": v["auto_reverted"],
                    }
                    for v in b_viols
                ],
            }
        )
        cur_epoch += bucket_sec
        b_idx += 1

    # Discrete events sorted chronologically for interactive scrubber
    discrete_events: list[dict[str, Any]] = []

    for ch in parsed_ledger:
        if start_dt <= ch["dt"] <= end_dt:
            discrete_events.append(
                {
                    "id": f"ledger_{ch['seq']}",
                    "type": "flag_change",
                    "timestamp": ch["timestamp"],
                    "summary": f"Flag Change: {ch['flag_name']} ({ch['event_type']})",
                    "flag_name": ch["flag_name"],
                    "event_type": ch["event_type"],
                    "actor": ch["actor"],
                    "environment": ch["environment"],
                    "details": ch["details"],
                }
            )

    for inc in parsed_incidents:
        if start_dt <= inc["dt"] <= end_dt:
            discrete_events.append(
                {
                    "id": f"inc_{inc['id']}",
                    "type": "incident",
                    "timestamp": inc["timestamp"],
                    "summary": f"Error {inc['status_code']} on {inc['endpoint']}",
                    "service": inc["service"],
                    "endpoint": inc["endpoint"],
                    "status_code": inc["status_code"],
                    "message": inc["message"],
                    "suspect_flags": inc["suspect_flags"],
                    "rollback_proposal": inc["rollback_proposal"],
                }
            )

    for v in parsed_violations:
        if start_dt <= v["dt"] <= end_dt:
            discrete_events.append(
                {
                    "id": f"violation_{v['id']}",
                    "type": "policy_violation",
                    "timestamp": v["timestamp"],
                    "summary": f"Violation: {v['rule_name']} on {v['flag_name']}",
                    "flag_name": v["flag_name"],
                    "rule_id": v["rule_id"],
                    "rule_name": v["rule_name"],
                    "severity": v["severity"],
                    "auto_reverted": v["auto_reverted"],
                    "message": v["message"],
                }
            )

    discrete_events.sort(key=lambda x: _parse_ts(x["timestamp"]))

    # Find top suspect overall across all incidents in the range
    suspect_summary = None
    all_suspects: list[dict[str, Any]] = []
    for inc in parsed_incidents:
        for s in inc.get("suspect_flags", []):
            all_suspects.append(s)

    if all_suspects:
        all_suspects.sort(key=lambda s: s.get("confidence", s.get("score", 0)), reverse=True)
        top = all_suspects[0]
        suspect_summary = {
            "flag_name": top.get("flag_name"),
            "confidence": top.get("confidence", top.get("score", 0.5)),
            "reason": top.get("reason", top.get("correlation_note", "")),
            "file": top.get("file"),
            "line": top.get("line"),
        }

    return {
        "buckets": buckets,
        "events": discrete_events,
        "total_errors": len(parsed_incidents),
        "total_flag_changes": len(parsed_ledger),
        "total_violations": len(parsed_violations),
        "time_range": {
            "start": start_dt.isoformat(),
            "end": end_dt.isoformat(),
            "bucket_seconds": bucket_sec,
        },
        "suspect_summary": suspect_summary,
        "correlation_disclaimer": CORRELATION_DISCLAIMER,
    }
