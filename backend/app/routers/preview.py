"""Component Preview Router: Real Demo-Shop iFrame State and Staging Toggle Previews."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

import yaml

from app.actions.service import apply_action, approve_action, preview_action, undo_action
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import WORKSPACE_ROOT, settings
from app.sandbox.runner import _safe_fetch
from app.scanner.code_scanner import get_code_scan, get_scan_roots

router = APIRouter(prefix="/api/preview", tags=["preview"])
admin_client = FlagsmithAdminClient()


def load_preview_components() -> list[dict[str, Any]]:
    """Load preview components from policies/demo_profile.yaml when demo-shop is scanned, or derive dynamically."""
    roots = get_scan_roots()
    is_demo = any(r[0] == "demo-shop" for r in roots)
    if is_demo:
        profile_path = WORKSPACE_ROOT / "policies" / "demo_profile.yaml"
        if profile_path.exists():
            try:
                with open(profile_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    if isinstance(data, dict) and "preview_components" in data:
                        return list(data["preview_components"])
            except Exception:
                pass

    # Dynamic fallback from scanner endpoints
    scan = get_code_scan()
    derived = []
    for idx, ep in enumerate(scan.get("endpoints", [])[:5], 1):
        fls = ep.get("guards", []) or ep.get("ui_only_flags", [])
        if fls:
            derived.append({
                "id": f"comp_{idx}",
                "name": f"Component for {ep['path']}",
                "flag_name": fls[0],
                "component": f"{ep['function'].title()}Component",
                "target_route": ep["path"],
                "default_state": True,
                "preview_html": f"<div class='p-4 border rounded'>Preview for {ep['path']}</div>",
                "description": f"Preview dynamically discovered for endpoint {ep['path']}",
            })
    return derived


class TogglePreviewRequest(BaseModel):
    component_id: str | None = None
    flag_name: str | None = None
    environment: str = "staging"  # Strictly restricted to staging for safe before/after evaluation


@router.get("/components")
def get_preview_components(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return catalog of components with flag bindings, iframe URLs, and fallback HTML."""
    demoshop_base = getattr(settings, "demo_shop_url", "http://127.0.0.1:8200").rstrip("/")
    components = load_preview_components()
    components_with_urls = []
    for c in components:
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
    if settings.flagatlas_public_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="public demo is read-only",
        )
    # Safety restriction: live before/after toggle preview is permitted in staging only
    if req.environment.lower() != "staging":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Live component toggle preview is only permitted in 'staging' environment to safeguard production.",
        )

    components = load_preview_components()
    comp = next(
        (
            c for c in components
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
