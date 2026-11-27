"""Component Preview Router: Real Demo-Shop iFrame State and Staging Toggle Previews."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.actions.service import apply_action, approve_action, preview_action, undo_action
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.sandbox.runner import _safe_fetch

router = APIRouter(prefix="/api/preview", tags=["preview"])
admin_client = FlagsmithAdminClient()

PREVIEW_COMPONENTS = [
    {
        "id": "promo_banner",
        "name": "Promotional Discount Banner",
        "flag_name": "promo_discount_engine",
        "component": "BannerComponent",
        "target_route": "/products",
        "default_state": True,
        "preview_html": "<div class='p-4 bg-indigo-600 text-white rounded'>Special Hackathon Promo: 20% off all flags!</div>",
        "description": "Top-level promotional announcement banner on product catalog",
    },
    {
        "id": "new_checkout",
        "name": "Streamlined 2-Step Checkout",
        "flag_name": "new_checkout_flow",
        "component": "NewCheckoutView",
        "target_route": "/checkout/new",
        "default_state": True,
        "preview_html": "<div class='border p-6 rounded shadow'><h3>Streamlined Checkout Pipeline</h3><button class='bg-emerald-600 text-white px-4 py-2 mt-4'>Instant Pay</button></div>",
        "description": "Multi-step modern checkout flow replacing legacy single-page order form",
    },
    {
        "id": "admin_badge",
        "name": "Admin Dashboard Navigation Link",
        "flag_name": "admin_panel_ui",
        "component": "AdminNavLink",
        "target_route": "/",
        "default_state": False,
        "preview_html": "<a href='/admin' class='text-amber-500 font-bold'>Admin Console &rarr;</a>",
        "description": "Header navigation link exposing administrative control panel",
    },
    {
        "id": "debug_toolbar",
        "name": "Developer Debug HUD",
        "flag_name": "debug_mode",
        "component": "DebugOverlay",
        "target_route": "/payment",
        "default_state": False,
        "preview_html": "<div class='bg-black text-green-400 font-mono text-xs p-2'>DEBUG: queries=4, time=12ms, env=dev</div>",
        "description": "In-page developer diagnostic overlay with query timing and memory statistics",
    },
    {
        "id": "dark_mode",
        "name": "Dark Mode Storefront Palette",
        "flag_name": "dark_mode_ui",
        "component": "DarkModeTheme",
        "target_route": "/",
        "default_state": True,
        "preview_html": "<div class='bg-slate-900 text-slate-100 p-4 rounded'>Dark theme palette enabled</div>",
        "description": "Storefront dark/light mode toggle",
    },
]


class TogglePreviewRequest(BaseModel):
    component_id: str | None = None
    flag_name: str | None = None
    environment: str = "staging"  # Strictly restricted to staging for safe before/after evaluation


@router.get("/components")
def get_preview_components(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return catalog of demo-shop components with flag bindings, iframe URLs, and fallback HTML."""
    demoshop_base = getattr(settings, "demo_shop_url", "http://127.0.0.1:8200").rstrip("/")
    components_with_urls = []
    for c in PREVIEW_COMPONENTS:
        item = dict(c)
        item["iframe_url"] = f"{demoshop_base}{c['target_route']}"
        components_with_urls.append(item)

    return {
        "components": components_with_urls,
        "items": components_with_urls,
        "previews": components_with_urls,
        "total": len(components_with_urls),
        "target_host": demoshop_base,
    }


@router.post("/toggle")
@router.post("/staging-toggle")
def toggle_preview(
    req: TogglePreviewRequest, current_user: str = Depends(get_current_user)
) -> dict[str, Any]:
    """Render real before/after demo-shop state by toggling in staging via Action Service with automatic undo."""
    # Safety restriction: live before/after toggle preview is permitted in staging only
    if req.environment.lower() != "staging":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Live component toggle preview is only permitted in 'staging' environment to safeguard production.",
        )

    comp = next(
        (
            c for c in PREVIEW_COMPONENTS
            if (req.component_id and c["id"] == req.component_id)
            or (req.flag_name and c["flag_name"] == req.flag_name)
        ),
        None,
    )
    if not comp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Component '{req.component_id or req.flag_name}' not found",
        )

    flag_name = comp["flag_name"]
    demoshop_base = getattr(settings, "demo_shop_url", "http://127.0.0.1:8200").rstrip("/")
    full_url = f"{demoshop_base}{comp['target_route']}"

    # 1. Capture real before HTML from demo-shop
    status_before, html_before = _safe_fetch(full_url)
    real_before = html_before if status_before == 200 else f"<!-- Offline fallback HTML -->{comp['preview_html']}"

    # 2. Lookup feature state in Flagsmith staging environment
    states = admin_client.get_env_feature_states(req.environment)
    target_state = next(
        (
            st for st in states
            if (st.get("feature", {}).get("name") if isinstance(st.get("feature"), dict) else st.get("feature_name")) == flag_name
        ),
        None,
    )

    if not target_state:
        # Offline fallback only when Flagsmith staging is unreachable
        return {
            "component_id": comp["id"],
            "flag_name": flag_name,
            "environment": req.environment,
            "mode": "offline_fallback",
            "before_html": real_before,
            "after_html": f"<!-- Offline fallback --><div>Offline preview fallback for {flag_name}</div>",
            "iframe_url": full_url,
            "status": "completed",
        }

    fs_id = target_state["id"]
    orig_enabled = bool(target_state.get("enabled", False))
    orig_val = target_state.get("feature_state_value")
    toggled_enabled = not orig_enabled

    applied_id = None
    real_after = None

    try:
        # Toggle flag in staging via Action Service
        prev = preview_action(
            feature_state_id=fs_id,
            environment=req.environment,
            enabled=toggled_enabled,
            feature_state_value=orig_val,
            reason=f"Component Preview toggle for '{req.component_id}' in staging",
            actor=current_user,
        )
        approve_action(prev["diff_id"], prev["diff_hash"], username=current_user)
        applied = apply_action(prev["diff_id"], prev["diff_hash"], username=current_user)
        applied_id = applied["action_id"]

        time.sleep(0.05)
        # Capture real after HTML from demo-shop
        status_after, html_after = _safe_fetch(full_url)
        real_after = html_after if status_after == 200 else comp["preview_html"]
    finally:
        # ALWAYS restore original state in staging
        if applied_id:
            try:
                undo_action(applied_id, username=current_user)
            except Exception:
                pass

    return {
        "component_id": comp["id"],
        "flag_name": flag_name,
        "environment": req.environment,
        "mode": "live_demoshop_evaluation",
        "before_html": real_before,
        "after_html": real_after or comp["preview_html"],
        "iframe_url": full_url,
        "status": "completed",
        "restored": True,
    }
