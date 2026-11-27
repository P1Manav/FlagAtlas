"""Collector and Flagsmith Webhook Router with Dual HMAC Verification and Replay Protection."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.auth import get_current_user
from app.collector.collector import sync_flagsmith_state
from app.config import settings
from app.policy.engine import evaluate_policies
from app.self_flags import refresh_self_flags

router = APIRouter(prefix="/api", tags=["collector"])

# In-memory replay protection: payload_hash -> timestamp
_seen_webhook_payloads: dict[str, float] = {}
REPLAY_WINDOW_SECONDS = 30.0


def check_replay_attack(payload_hash: str) -> bool:
    """Check if webhook payload hash was already ingested within replay window."""
    now = time.time()
    cutoff = now - REPLAY_WINDOW_SECONDS
    # Purge stale hashes
    stale_keys = [k for k, t in _seen_webhook_payloads.items() if t < cutoff]
    for k in stale_keys:
        _seen_webhook_payloads.pop(k, None)

    if payload_hash in _seen_webhook_payloads:
        return True
    _seen_webhook_payloads[payload_hash] = now
    return False


@router.post("/collector/sync")
def trigger_sync(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Manually poll Flagsmith Admin API, diff states, update ledger, and evaluate policies."""
    res = sync_flagsmith_state(actor=current_user)
    refresh_self_flags()
    # Evaluate policies after sync
    evaluate_policies(auto_revert_enabled=True)
    res["synced_flags"] = res.get("flags_synced", 0)
    return res


@router.post("/webhooks/flagsmith")
async def receive_flagsmith_webhook(
    request: Request,
    x_flagsmith_signature: str | None = Header(None, alias="X-Flagsmith-Signature"),
) -> dict[str, Any]:
    """Ingest real-time Flagsmith webhooks, verify raw and canonical HMAC signatures, and protect against replay."""
    if not x_flagsmith_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Flagsmith-Signature header",
        )

    raw_body = await request.body()
    try:
        data = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON in webhook request body",
        )

    secret_bytes = settings.flagsmith_webhook_secret.encode("utf-8")

    # 1. Primary verification: raw request bytes
    raw_sig = hmac.new(secret_bytes, raw_body, hashlib.sha256).hexdigest()

    # 2. Fallback verification: canonical sort_keys representations
    canonical_compact = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    canonical_compact_sig = hmac.new(secret_bytes, canonical_compact, hashlib.sha256).hexdigest()

    canonical_spaced = json.dumps(data, sort_keys=True).encode("utf-8")
    canonical_spaced_sig = hmac.new(secret_bytes, canonical_spaced, hashlib.sha256).hexdigest()

    rec_sig = x_flagsmith_signature.strip()
    valid_sig = (
        hmac.compare_digest(rec_sig, raw_sig)
        or hmac.compare_digest(rec_sig, canonical_compact_sig)
        or hmac.compare_digest(rec_sig, canonical_spaced_sig)
    )

    if not valid_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid HMAC webhook signature",
        )

    # Replay protection by SHA-256 payload digest
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    if check_replay_attack(payload_hash):
        return {
            "status": "duplicate_ignored",
            "message": "Webhook payload previously ingested within replay protection window",
            "payload_hash": payload_hash,
        }

    event_type = data.get("event_type", "FLAG_UPDATED") if isinstance(data, dict) else "UNKNOWN"

    def _process_webhook(actor: str) -> dict[str, Any]:
        sync_res_inner = sync_flagsmith_state(actor=actor)
        refresh_self_flags()
        evaluate_policies(auto_revert_enabled=True)
        return sync_res_inner

    # If payload is empty {} (Flagsmith FLAG_DELETED quirk), respond gracefully
    if not data:
        sync_res = await asyncio.to_thread(_process_webhook, "webhook:flagsmith")
        return {"status": "ok", "message": "Empty webhook payload processed", "sync_result": sync_res}

    # Trigger collector state synchronization + self-flags refresh off the event loop
    actor_name = f"webhook:{data.get('changed_by', 'flagsmith')}"
    sync_res = await asyncio.to_thread(_process_webhook, actor_name)

    return {
        "status": "processed",
        "event_type": event_type,
        "sync_result": sync_res,
    }
