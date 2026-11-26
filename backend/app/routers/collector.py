"""Collector and Flagsmith Webhook Router."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.auth import get_current_user
from app.collector.collector import sync_flagsmith_state
from app.config import settings

router = APIRouter(prefix="/api", tags=["collector"])


@router.post("/collector/sync")
def trigger_sync(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Manually poll Flagsmith Admin API, diff states, and update ledger."""
    res = sync_flagsmith_state(actor=current_user)
    return res


@router.post("/webhooks/flagsmith")
async def receive_flagsmith_webhook(
    request: Request,
    x_flagsmith_signature: str | None = Header(None, alias="X-Flagsmith-Signature"),
) -> dict[str, Any]:
    """Ingest real-time Flagsmith webhooks, verify canonical HMAC signature, and update ledger."""
    if not x_flagsmith_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Flagsmith-Signature header",
        )

    raw_body = await request.body()
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON in webhook request body",
        )

    # Compute expected signature using canonical sort_keys=True
    canonical_bytes = json.dumps(data, sort_keys=True).encode("utf-8")
    secret_bytes = settings.flagsmith_webhook_secret.encode("utf-8")
    expected_sig = hmac.new(secret_bytes, canonical_bytes, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(x_flagsmith_signature.strip(), expected_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid HMAC webhook signature",
        )

    event_type = data.get("event_type", "UNKNOWN")

    # If payload is empty {} (Flagsmith FLAG_DELETED quirk), respond gracefully
    if not data:
        return {"status": "ok", "message": "Empty webhook payload received"}

    # Trigger collector state synchronization
    sync_res = sync_flagsmith_state(actor=f"webhook:{data.get('changed_by', 'flagsmith')}")
    return {
        "status": "processed",
        "event_type": event_type,
        "sync_result": sync_res,
    }
