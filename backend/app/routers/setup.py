"""Setup Health & Onboarding Checklist Router for FlagAtlas Start Here."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse

from app.ai.service import ai_service
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import WORKSPACE_ROOT, settings
from app.db.ledger import verify_ledger_chain
from app.db.session import get_connection
from app.self_flags import get_self_flag_status

router = APIRouter(prefix="/api/setup", tags=["setup"])


def _http_probe(url: str, timeout: float = 1.5) -> tuple[bool, int | None, str]:
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url)
            return resp.status_code < 400, resp.status_code, ""
    except Exception as exc:
        return False, None, str(exc)


@router.get("/health")
def get_setup_health(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Check live status of Flagsmith API/UI, seed, webhook, collector, demo-shop, Ollama, and ledger."""
    checks: list[dict[str, Any]] = []

    fs_api_url = settings.flagsmith_url.rstrip("/")
    fs_ui_url = "http://127.0.0.1:8080"
    demoshop_url = settings.demo_shop_url.rstrip("/")

    # 1. Flagsmith API
    fs_ok, fs_code, fs_err = _http_probe(f"{fs_api_url}/version/")
    checks.append({
        "id": "flagsmith_api",
        "label": "Flagsmith API",
        "ok": fs_ok,
        "status_text": f"Online ({fs_code})" if fs_ok else "Unreachable",
        "detail": fs_api_url if fs_ok else (fs_err or "Connection refused"),
        "fix_hint": "Run scripts/demo_up.ps1 (or scripts/start_local.ps1 -WithFlagsmithUi -Seed).",
        "url": fs_api_url,
    })

    # 2. Flagsmith Dashboard UI (:8080 native or :8000 Docker)
    ui_ok, ui_code, ui_err = _http_probe(f"{fs_ui_url}/health")
    if not ui_ok and fs_ok:
        # Check Docker single-port :8000 UI fallback
        root_ok, _, _ = _http_probe(f"{fs_api_url}/")
        if root_ok:
            ui_ok = True
            fs_ui_url = fs_api_url
    checks.append({
        "id": "flagsmith_ui",
        "label": "Flagsmith Dashboard UI",
        "ok": ui_ok,
        "status_text": "Ready" if ui_ok else "Not Running",
        "detail": fs_ui_url if ui_ok else (ui_err or "Port 8080 not listening"),
        "fix_hint": "Start with -WithFlagsmithUi (native) or use Docker mode on :8000.",
        "url": fs_ui_url,
    })

    # 3. Seeded Inventory & Keys
    snap_count = 0
    last_sync_at: str | None = None
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS cnt, MAX(updated_at) AS max_ts FROM flag_snapshots")
        row = cur.fetchone()
        if row:
            snap_count = int(row["cnt"] or 0)
            last_sync_at = row["max_ts"]
    finally:
        conn.close()

    seeded_ok = snap_count >= 18 and bool(settings.flagsmith_prod_env_key)
    checks.append({
        "id": "seeded",
        "label": "Flagsmith Seed & .env Keys",
        "ok": seeded_ok,
        "status_text": f"{snap_count} flags synced" if seeded_ok else f"Incomplete ({snap_count} flags)",
        "detail": f"DemoShop flags={snap_count}, prod_key={'set' if settings.flagsmith_prod_env_key else 'missing'}",
        "fix_hint": "Run `.venv/Scripts/python.exe scripts/seed.py` then click Sync in the top bar.",
        "url": None,
    })

    # 4. Webhook registered in Flagsmith
    wh_ok = False
    wh_detail = "Not checked (Flagsmith offline)"
    if fs_ok and settings.flagsmith_user_token and settings.flagsmith_prod_env_key:
        try:
            with httpx.Client(base_url=fs_api_url, timeout=2.0) as client:
                wr = client.get(
                    f"/api/v1/environments/{settings.flagsmith_prod_env_key}/webhooks/",
                    headers={"Authorization": f"Token {settings.flagsmith_user_token}"},
                )
                if wr.status_code == 200:
                    data = wr.json()
                    items = data.get("results", data) if isinstance(data, dict) else data
                    active = [w for w in items if w.get("enabled") and "8100/api/webhooks/flagsmith" in str(w.get("url", ""))]
                    wh_ok = len(active) > 0
                    wh_detail = active[0]["url"] if wh_ok else f"Found {len(items)} webhooks, none pointing to :8100"
                else:
                    wh_detail = f"HTTP {wr.status_code}"
        except Exception as exc:
            wh_detail = str(exc)
    checks.append({
        "id": "webhook",
        "label": "Flagsmith Webhook Registered",
        "ok": wh_ok,
        "status_text": "Active" if wh_ok else "Missing / Unverified",
        "detail": wh_detail,
        "fix_hint": "Run scripts/seed.py to register http://127.0.0.1:8100/api/webhooks/flagsmith.",
        "url": None,
    })

    # 5. Collector Last Sync + Self-Flags Sync
    sf_status = get_self_flag_status()
    collector_ok = bool(last_sync_at) and snap_count > 0
    checks.append({
        "id": "collector",
        "label": "Collector & Self-Flags Sync",
        "ok": collector_ok,
        "status_text": "Synced" if collector_ok else "Never Synced",
        "detail": f"Snapshot sync: {last_sync_at or 'none'} | Self-flags stale={sf_status['stale']}",
        "fix_hint": "Click the Sync icon in the FlagAtlas top bar.",
        "url": None,
    })

    # 6. DemoShop Running
    ds_ok, ds_code, ds_err = _http_probe(f"{demoshop_url}/health")
    checks.append({
        "id": "demo_shop",
        "label": "DemoShop Storefront & Scenario Lab",
        "ok": ds_ok,
        "status_text": f"Online ({ds_code})" if ds_ok else "Offline",
        "detail": demoshop_url if ds_ok else (ds_err or "Port 8200 not listening"),
        "fix_hint": "Start demo-shop via scripts/demo_up.ps1.",
        "url": demoshop_url,
    })

    # 7. AI Copilot (Groq Cloud API / Template Fallback)
    ai_health = ai_service.check_health()
    ai_up = bool(ai_health.get("groq_reachable") or ai_health.get("ollama_reachable"))
    model_name = ai_health.get("model") or ai_health.get("ollama_model") or "qwen/qwen3.8-27b"
    checks.append({
        "id": "ollama",
        "label": "AI Copilot (Groq Cloud API / Template Fallback)",
        "ok": True,  # Template fallback is intentional and healthy
        "status_text": f"Groq AI ({model_name})" if ai_up else "Template Fallback (Ready)",
        "detail": (
            f"Groq API connected with model {model_name}"
            if ai_up
            else "Groq API key not set or offline; deterministic BM25+template answers active."
        ),
        "fix_hint": "Optional: set GROQ_API_KEY in .env for ultra-fast cloud LLM reasoning.",
        "url": None,
    })

    # 8. Hash-Chained Ledger Integrity
    ledger_res = verify_ledger_chain()
    ledger_ok = bool(ledger_res.get("valid", False))
    checks.append({
        "id": "ledger",
        "label": "SHA-256 Ledger Integrity",
        "ok": ledger_ok,
        "status_text": f"Valid ({ledger_res.get('total_entries', 0)} blocks)" if ledger_ok else "BROKEN",
        "detail": ledger_res.get("message", ""),
        "fix_hint": "If tampered during testing, verify `.runtime/flagatlas.db` or restore baseline.",
        "url": None,
    })

    return {
        "checks": checks,
        "all_core_ok": all(c["ok"] for c in checks if c["id"] in ("flagsmith_api", "seeded", "collector", "demo_shop", "ledger")),
        "self_flags_status": sf_status,
        "urls": {
            "flagsmith_ui": fs_ui_url,
            "flagsmith_api": fs_api_url,
            "demo_shop": demoshop_url,
            "scenario_lab": f"{demoshop_url}/lab",
            "api_docs": f"{settings.flagatlas_api_url.rstrip('/')}/docs",
        },
    }


ALLOWED_ONBOARDING_DOCS = {
    "DEMO_FLOW.md": WORKSPACE_ROOT / "docs" / "DEMO_FLOW.md",
    "FLAGSMITH_101.md": WORKSPACE_ROOT / "docs" / "FLAGSMITH_101.md",
}


@router.get("/docs/{doc_name}", response_class=PlainTextResponse)
def get_onboarding_doc(
    doc_name: str,
    current_user: str = Depends(get_current_user),
) -> PlainTextResponse:
    """Serve allowlisted beginner guides (DEMO_FLOW.md, FLAGSMITH_101.md) linked from Start Here."""
    if ".." in doc_name or "/" in doc_name or "\\" in doc_name:
        raise HTTPException(status_code=400, detail="Path traversal not allowed")
    target = ALLOWED_ONBOARDING_DOCS.get(doc_name)
    if target is None or not target.exists():
        raise HTTPException(status_code=404, detail="Onboarding guide not found")
    return PlainTextResponse(target.read_text(encoding="utf-8"), media_type="text/markdown; charset=utf-8")
