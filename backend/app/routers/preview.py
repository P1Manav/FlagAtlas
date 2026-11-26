"""Component Preview Router for Target Application UI Components."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user

router = APIRouter(prefix="/api/preview", tags=["preview"])

PREVIEW_COMPONENTS = [
    {
        "id": "promo_banner",
        "name": "Promotional Discount Banner",
        "flag_name": "promo_discount_engine",
        "component": "BannerComponent",
        "default_state": True,
        "preview_html": "<div class='p-4 bg-indigo-600 text-white rounded'>Special Hackathon Promo: 20% off all flags!</div>",
        "description": "Top-level promotional announcement banner on product catalog",
    },
    {
        "id": "new_checkout",
        "name": "Streamlined 2-Step Checkout",
        "flag_name": "new_checkout_pipeline",
        "component": "NewCheckoutView",
        "default_state": True,
        "preview_html": "<div class='border p-6 rounded shadow'><h3>Streamlined Checkout Pipeline</h3><button class='bg-emerald-600 text-white px-4 py-2 mt-4'>Instant Pay</button></div>",
        "description": "Multi-step modern checkout pipeline replacing legacy single-page order form",
    },
    {
        "id": "admin_badge",
        "name": "Admin Dashboard Navigation Link",
        "flag_name": "admin_panel_ui",
        "component": "AdminNavLink",
        "default_state": False,
        "preview_html": "<a href='/admin' class='text-amber-500 font-bold'>Admin Console &rarr;</a>",
        "description": "Header navigation link exposing administrative control panel",
    },
    {
        "id": "debug_toolbar",
        "name": "Developer Debug HUD",
        "flag_name": "debug_mode",
        "component": "DebugOverlay",
        "default_state": False,
        "preview_html": "<div class='bg-black text-green-400 font-mono text-xs p-2'>DEBUG: queries=4, time=12ms, env=dev</div>",
        "description": "In-page developer diagnostic overlay with query timing and memory statistics",
    },
]


@router.get("/components")
def get_preview_components(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return catalog of demo-shop components with flag bindings for isolated local toggle preview."""
    return {
        "components": PREVIEW_COMPONENTS,
        "items": PREVIEW_COMPONENTS,
        "previews": PREVIEW_COMPONENTS,
        "total": len(PREVIEW_COMPONENTS),
    }
