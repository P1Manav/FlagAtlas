"""DemoShop target FastAPI application for FlagAtlas analysis and live Flagsmith showcase."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Form, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from flag_client import (
    DEMO_IDENTITIES,
    flag_client,
    get_feature_value,
    is_client_feature_enabled,
    is_feature_enabled,
)

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
ERROR_LOG_PATH = ROOT_DIR / ".runtime" / "demo-shop-errors.jsonl"

PRODUCTS = [
    {
        "id": 1,
        "sku": "SKU-FLAG-001",
        "name": "Cloud Atlas Hoodie",
        "category": "Apparel",
        "badge": "Best Seller",
        "description": "Heavyweight developer fleece with encrypted audit-stitching.",
        "price": 59.00,
    },
    {
        "id": 2,
        "sku": "SKU-FLAG-002",
        "name": "Feature Toggle Mug",
        "category": "Gear",
        "badge": "New",
        "description": "Ceramic mug with binary ON/OFF toggle print.",
        "price": 18.50,
    },
    {
        "id": 3,
        "sku": "SKU-FLAG-003",
        "name": "Zero-Trust Stickers",
        "category": "Accessories",
        "badge": "Pack of 12",
        "description": "Matte security reviewer pack for laptops & racks.",
        "price": 9.00,
    },
    {
        "id": 4,
        "sku": "SKU-FLAG-004",
        "name": "Rollback Mechanical Keycap",
        "category": "Hardware",
        "badge": "Limited",
        "description": "Anodized ESC keycap engraved with SHA-256 chain icon.",
        "price": 24.00,
    },
]

ERROR_RING_BUFFER: deque[dict[str, Any]] = deque(maxlen=100)
RATE_LIMIT_BUCKETS: dict[str, deque[float]] = {}

app = FastAPI(title="DemoShop", version="0.2.0")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _is_demo_mode() -> bool:
    return os.environ.get("DEMO_MODE", "true").strip().lower() in ("1", "true", "yes")


def _current_user(request: Request) -> str | None:
    user = request.cookies.get("demo_user")
    return user.strip() if user and user.strip() else None


def _get_cart(request: Request) -> list[str]:
    raw = request.cookies.get("demo_cart")
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x) for x in parsed]
    except Exception:
        pass
    return []


def _price_products(vip_enabled: bool, vip_value: Any, promo_active: bool) -> list[dict[str, Any]]:
    is_vip_tier = bool(vip_enabled and str(vip_value or "").lower() == "vip_30_off")
    enriched: list[dict[str, Any]] = []
    for p in PRODUCTS:
        base_price = float(p["price"])
        final_price = base_price
        discount_reason = None
        if is_vip_tier:
            final_price = round(base_price * 0.70, 2)
            discount_reason = "VIP 30% Off (vip_pricing_override)"
        elif promo_active:
            final_price = round(base_price * 0.90, 2)
            discount_reason = "Promo 10% Off (promo_discount_engine)"
        enriched.append({
            **p,
            "final_price": final_price,
            "has_discount": final_price < base_price,
            "discount_reason": discount_reason,
        })
    return enriched


def _common_ctx(request: Request, user_id: str | None) -> dict[str, Any]:
    dark_mode = is_client_feature_enabled("dark_mode_ui", user_id)
    show_admin_link = is_client_feature_enabled("admin_panel_ui", user_id)
    debug_mode = is_feature_enabled("debug_mode", user_id)
    new_checkout = is_feature_enabled("new_checkout_flow", user_id)
    promo_active = is_feature_enabled("promo_discount_engine", user_id)
    rate_limit_rpm = get_feature_value("rate_limit_rpm", user_id, "60")
    fraud_threshold = get_feature_value("fraud_scoring_strict", user_id, "0.75")
    payment_auth_required = is_feature_enabled("payment_auth_required", user_id)
    admin_api_guard = is_feature_enabled("admin_api_guard", user_id)
    cart = _get_cart(request)
    identity_meta = DEMO_IDENTITIES.get(user_id or "", {})

    promo_meta = flag_client.get_server_flags(user_id).get("promo_discount_engine", {})
    promo_reason = str(promo_meta.get("reason", ""))
    b_needs_a_warning = bool(
        not new_checkout and (promo_active or "depends-on-new_checkout_flow" in promo_reason)
    )
    return {
        "request": request,
        "user_id": user_id,
        "identity_traits": identity_meta.get("traits", {}),
        "demo_identities": DEMO_IDENTITIES,
        "cart_count": len(cart),
        "dark_mode": dark_mode,
        "show_admin_link": show_admin_link,
        "debug_mode": debug_mode,
        "new_checkout": new_checkout,
        "promo_active": promo_active,
        "b_needs_a_warning": b_needs_a_warning,
        "rate_limit_rpm": rate_limit_rpm,
        "fraud_threshold": fraud_threshold,
        "payment_auth_required": payment_auth_required,
        "admin_api_guard": admin_api_guard,
        "flagsmith_ui_url": flag_client.ui_url,
        "flagatlas_ui_url": (os.environ.get("FLAGATLAS_FRONTEND_URL") or "http://127.0.0.1:5173").rstrip("/"),
        "demo_mode": _is_demo_mode(),
        "debug_hud_json": json.dumps(
            {
                "route": str(request.url.path),
                "identity": user_id or "anonymous",
                "dark_mode_ui": dark_mode,
                "payment_auth_required": payment_auth_required,
                "new_checkout_flow": new_checkout,
                "promo_discount_engine": promo_active,
                "rate_limit_rpm": rate_limit_rpm,
                "fraud_scoring_strict": fraud_threshold,
            },
            indent=2,
        ),
    }


def _record_error(
    error_type: str,
    message: str,
    route: str,
    flag_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "demo-shop",
        "error_type": error_type,
        "message": message,
        "route": route,
        "flag_context": flag_context or {},
    }
    ERROR_RING_BUFFER.appendleft(event)
    try:
        ERROR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with ERROR_LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")
    except OSError:
        pass

    flagatlas_url = (os.environ.get("FLAGATLAS_API_URL") or "http://127.0.0.1:8100").rstrip("/")
    try:
        with httpx.Client(timeout=0.5) as client:
            client.post(f"{flagatlas_url}/api/incidents/ingest", json=event)
    except httpx.HTTPError:
        pass
    return event


def _check_rate_limit(client_key: str, rpm: int) -> bool:
    if rpm <= 0:
        return False
    now = time.monotonic()
    bucket = RATE_LIMIT_BUCKETS.setdefault(client_key, deque())
    while bucket and (now - bucket[0]) >= 60.0:
        bucket.popleft()
    if len(bucket) >= rpm:
        return False
    bucket.append(now)
    return True


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "demo-shop"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    ctx = _common_ctx(request, user_id)
    vip_enabled = is_feature_enabled("vip_pricing_override", user_id)
    vip_value = get_feature_value("vip_pricing_override", user_id, "standard_tier")
    ctx.update(
        {
            "title": "DemoShop — Flagsmith Live Showcase",
            "banner_variant": get_feature_value("checkout_banner_experiment", user_id, "control_banner"),
            "vip_enabled": vip_enabled,
            "vip_value": vip_value,
            "products": _price_products(vip_enabled, vip_value, ctx["promo_active"]),
        }
    )
    return templates.TemplateResponse(request, "index.html", ctx)


@app.post("/switch-identity")
async def switch_identity(request: Request, user_id: str = Form("anonymous")) -> RedirectResponse:
    referer = request.headers.get("referer") or "/products"
    resp = RedirectResponse(url=referer, status_code=status.HTTP_303_SEE_OTHER)
    clean = user_id.strip()
    if not clean or clean == "anonymous":
        resp.delete_cookie("demo_user")
    else:
        resp.set_cookie(key="demo_user", value=clean, httponly=True, samesite="lax")
    flag_client.clear_cache()
    return resp


@app.post("/cart/add")
async def cart_add(request: Request, sku: str = Form("SKU-FLAG-001")) -> RedirectResponse:
    cart = _get_cart(request)
    cart.append(sku)
    referer = request.headers.get("referer") or "/products"
    resp = RedirectResponse(url=referer, status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(key="demo_cart", value=json.dumps(cart[-20:]), httponly=True, samesite="lax")
    return resp


@app.post("/cart/clear")
async def cart_clear(request: Request) -> RedirectResponse:
    referer = request.headers.get("referer") or "/products"
    resp = RedirectResponse(url=referer, status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie("demo_cart")
    return resp


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Login & Identity Switcher",
            "vip_enabled": is_feature_enabled("vip_pricing_override", user_id),
            "vip_value": get_feature_value("vip_pricing_override", user_id, "standard_tier"),
        }
    )
    return templates.TemplateResponse(request, "login.html", ctx)


@app.post("/login")
async def login_submit(request: Request) -> Response:
    content_type = (request.headers.get("content-type") or "").lower()
    is_json = "application/json" in content_type
    payload: dict[str, Any] = {}
    if is_json:
        try:
            raw = await request.json()
            if isinstance(raw, dict):
                payload = raw
        except Exception:
            return JSONResponse({"detail": "Invalid JSON payload."}, status_code=400)
    else:
        form = await request.form()
        payload = {k: v for k, v in form.items()}

    clean_user = ""
    for key in ("user_id", "username", "email"):
        if key not in payload or payload[key] is None:
            continue
        val = payload[key]
        if not isinstance(val, str):
            if is_json:
                return JSONResponse(
                    {"detail": f"{key} must be a string."},
                    status_code=400,
                )
            return HTMLResponse("User identifier must be a string.", status_code=400)
        stripped = val.strip()
        if stripped:
            clean_user = stripped
            break

    if not clean_user:
        if is_json:
            return JSONResponse(
                {"detail": "user_id, username, or email is required."},
                status_code=400,
            )
        return HTMLResponse("User identifier is required.", status_code=400)

    raw_tier = payload.get("tier")
    if raw_tier is not None and not isinstance(raw_tier, str):
        if is_json:
            return JSONResponse({"detail": "tier must be a string."}, status_code=400)
        return HTMLResponse("Tier must be a string.", status_code=400)
    clean_tier = raw_tier.strip() if isinstance(raw_tier, str) else ""
    if clean_tier:
        flag_client.sync_identity_traits(
            clean_user,
            [{"trait_key": "tier", "trait_value": clean_tier}],
        )
    is_feature_enabled("vip_pricing_override", clean_user)

    if is_json:
        resp: Response = JSONResponse(
            {"status": "authenticated", "user_id": clean_user, "tier": clean_tier or None},
            status_code=200,
        )
    else:
        resp = RedirectResponse(url="/products", status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(key="demo_user", value=clean_user, httponly=True, samesite="lax")
    return resp


@app.get("/logout")
def logout() -> RedirectResponse:
    resp = RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie("demo_user")
    return resp


@app.get("/products", response_class=HTMLResponse)
def products_page(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    ctx = _common_ctx(request, user_id)
    vip_enabled = is_feature_enabled("vip_pricing_override", user_id)
    vip_value = get_feature_value("vip_pricing_override", user_id, "standard_tier")
    ctx.update(
        {
            "title": "DemoShop — Products",
            "vip_enabled": vip_enabled,
            "vip_value": vip_value,
            "banner_variant": get_feature_value("checkout_banner_experiment", user_id, "control_banner"),
            "products": _price_products(vip_enabled, vip_value, ctx["promo_active"]),
        }
    )
    return templates.TemplateResponse(request, "products.html", ctx)


@app.get("/checkout/old", response_class=HTMLResponse)
def checkout_old_get(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    bypass = is_feature_enabled("legacy_checkout_bypass", user_id)
    guest_ok = is_feature_enabled("guest_checkout_enabled", user_id)
    if not user_id and not bypass and not guest_ok:
        return HTMLResponse("Authentication required for legacy checkout.", status_code=401)
    warning = "Auth bypassed via legacy_checkout_bypass flag!" if (not user_id and bypass) else None
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Legacy Checkout",
            "checkout_title": "Legacy Checkout (/checkout/old)",
            "checkout_mode": "legacy",
            "form_action": "/checkout/old",
            "warning": warning,
            "status_message": None,
            "promo_active": False,
            "credit_check": False,
            "ledger_v2": False,
        }
    )
    return templates.TemplateResponse(request, "checkout.html", ctx)


@app.post("/checkout/old", response_class=HTMLResponse)
def checkout_old_post(
    request: Request,
    item_sku: str = Form("SKU-FLAG-001"),
) -> HTMLResponse:
    user_id = _current_user(request)
    bypass = is_feature_enabled("legacy_checkout_bypass", user_id)
    guest_ok = is_feature_enabled("guest_checkout_enabled", user_id)
    if not user_id and not bypass and not guest_ok:
        return HTMLResponse("Authentication required for legacy checkout.", status_code=401)
    warning = "Legacy checkout processed without login (legacy_checkout_bypass=true)" if (not user_id and bypass) else None
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Legacy Checkout",
            "checkout_title": "Legacy Checkout (/checkout/old)",
            "checkout_mode": "legacy",
            "form_action": "/checkout/old",
            "warning": warning,
            "status_message": f"Legacy order staged for {item_sku}. Proceed to /payment.",
            "promo_active": False,
            "credit_check": False,
            "ledger_v2": False,
        }
    )
    return templates.TemplateResponse(request, "checkout.html", ctx)


@app.get("/checkout/new", response_class=HTMLResponse)
def checkout_new_get(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    if not is_feature_enabled("new_checkout_flow", user_id):
        return HTMLResponse("New checkout flow is currently disabled.", status_code=503)
    promo_active = is_feature_enabled("promo_discount_engine", user_id)
    credit_check = is_feature_enabled("credit_check_gate", user_id)
    ledger_v2 = is_feature_enabled("order_ledger_v2_migration", user_id)
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Modern Checkout v2",
            "checkout_title": "Checkout v2 (/checkout/new)",
            "checkout_mode": "modern",
            "form_action": "/checkout/new",
            "warning": None,
            "status_message": None,
            "promo_active": promo_active,
            "credit_check": credit_check,
            "ledger_v2": ledger_v2,
        }
    )
    return templates.TemplateResponse(request, "checkout.html", ctx)


@app.post("/checkout/new", response_class=HTMLResponse)
def checkout_new_post(
    request: Request,
    item_sku: str = Form("SKU-FLAG-001"),
    promo_code: str = Form(""),
) -> HTMLResponse:
    user_id = _current_user(request)
    if not is_feature_enabled("new_checkout_flow", user_id):
        return HTMLResponse("New checkout flow is currently disabled.", status_code=503)
    promo_active = is_feature_enabled("promo_discount_engine", user_id)
    credit_check = is_feature_enabled("credit_check_gate", user_id)
    ledger_v2 = is_feature_enabled("order_ledger_v2_migration", user_id)
    promo_note = f" (promo {promo_code} applied)" if (promo_active and promo_code) else ""
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Modern Checkout v2",
            "checkout_title": "Checkout v2 (/checkout/new)",
            "checkout_mode": "modern",
            "form_action": "/checkout/new",
            "warning": None,
            "status_message": f"Order v2 staged for {item_sku}{promo_note}. Proceed to /payment.",
            "promo_active": promo_active,
            "credit_check": credit_check,
            "ledger_v2": ledger_v2,
        }
    )
    return templates.TemplateResponse(request, "checkout.html", ctx)


@app.get("/payment", response_class=HTMLResponse)
def payment_get(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    auth_required = is_feature_enabled("payment_auth_required", user_id)
    fraud_threshold = get_feature_value("fraud_scoring_strict", user_id, "0.75")
    debug_enabled = is_feature_enabled("debug_mode", user_id)
    rpm_raw = get_feature_value("rate_limit_rpm", user_id, "60")
    debug_details = None
    if debug_enabled:
        debug_details = json.dumps(
            {
                "debug_mode": True,
                "flagsmith_url": flag_client.base_url,
                "user_id": user_id,
                "payment_auth_required": auth_required,
                "fraud_scoring_strict": fraud_threshold,
            },
            indent=2,
        )
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Payment",
            "auth_required": auth_required,
            "fraud_threshold": fraud_threshold,
            "rate_limit_rpm": rpm_raw,
            "error_message": None if (auth_required and user_id) or not auth_required else "Login required before payment.",
            "payment_result": None,
            "debug_details": debug_details,
        }
    )
    return templates.TemplateResponse(request, "payment.html", ctx)


@app.post("/payment", response_class=HTMLResponse)
async def payment_post(request: Request) -> Response:
    content_type = (request.headers.get("content-type") or "").lower()
    is_json = "application/json" in content_type
    payload: dict[str, Any] = {}
    if is_json:
        try:
            raw = await request.json()
            if isinstance(raw, dict):
                payload = raw
        except Exception:
            return JSONResponse({"detail": "Invalid JSON payload."}, status_code=400)
    else:
        form = await request.form()
        payload = {k: v for k, v in form.items()}

    raw_amount = payload.get("amount", 49.99 if not is_json else None)
    if isinstance(raw_amount, bool):
        amount = float("nan")
    else:
        try:
            amount = float(raw_amount)
        except (TypeError, ValueError):
            amount = float("nan")

    user_id = _current_user(request)
    auth_required = is_feature_enabled("payment_auth_required", user_id)
    fraud_threshold = get_feature_value("fraud_scoring_strict", user_id, "0.75")
    rpm_raw = get_feature_value("rate_limit_rpm", user_id, "60")
    try:
        rpm = int(str(rpm_raw))
    except ValueError:
        rpm = 60

    if not math.isfinite(amount) or amount <= 0:
        if is_json:
            return JSONResponse(
                {"detail": "Payment amount must be greater than 0."},
                status_code=422,
            )
        ctx = _common_ctx(request, user_id)
        ctx.update(
            {
                "title": "DemoShop — Payment",
                "auth_required": auth_required,
                "fraud_threshold": fraud_threshold,
                "rate_limit_rpm": rpm,
                "error_message": "422 Unprocessable Entity: payment amount must be greater than 0.",
                "payment_result": None,
                "debug_details": None,
            }
        )
        return templates.TemplateResponse(request, "payment.html", ctx, status_code=422)

    client_host = request.client.host if request.client else "unknown"
    if not _check_rate_limit(client_host, rpm):
        if is_json:
            return JSONResponse({"detail": "Rate limit exceeded on /payment"}, status_code=429)
        return HTMLResponse("Rate limit exceeded on /payment", status_code=429)

    bypass = is_feature_enabled("legacy_checkout_bypass", user_id)
    debug_enabled = is_feature_enabled("debug_mode", user_id)

    debug_details = None
    if debug_enabled:
        debug_details = json.dumps(
            {
                "debug_mode": True,
                "flagsmith_url": flag_client.base_url,
                "user_id": user_id,
                "payment_auth_required": auth_required,
                "legacy_checkout_bypass": bypass,
                "fraud_scoring_strict": fraud_threshold,
                "rate_limit_rpm": rpm,
            },
            indent=2,
        )

    if auth_required and not user_id and not bypass:
        if is_json:
            return JSONResponse(
                {"detail": "401 Unauthorized: authentication required for payment."},
                status_code=401,
            )
        ctx = _common_ctx(request, user_id)
        ctx.update(
            {
                "title": "DemoShop — Payment",
                "auth_required": auth_required,
                "fraud_threshold": fraud_threshold,
                "rate_limit_rpm": rpm,
                "error_message": "401 Unauthorized: authentication required for payment.",
                "payment_result": None,
                "debug_details": debug_details,
            }
        )
        return templates.TemplateResponse(request, "payment.html", ctx, status_code=401)

    # Enforce fraud_scoring_strict remote config threshold on unusually large synthetic amounts
    try:
        f_cutoff = float(str(fraud_threshold))
    except ValueError:
        f_cutoff = 0.75
    synthetic_risk = min(0.99, amount / 2000.0)
    if amount > 1000.0 and synthetic_risk >= f_cutoff:
        if is_json:
            return JSONResponse(
                {"detail": f"Blocked by fraud_scoring_strict={f_cutoff} (synthetic risk={synthetic_risk:.2f})"},
                status_code=403,
            )
        ctx = _common_ctx(request, user_id)
        ctx.update(
            {
                "title": "DemoShop — Payment",
                "auth_required": auth_required,
                "fraud_threshold": fraud_threshold,
                "rate_limit_rpm": rpm,
                "error_message": f"Blocked by fraud_scoring_strict={f_cutoff} (synthetic risk={synthetic_risk:.2f}).",
                "payment_result": None,
                "debug_details": debug_details,
            }
        )
        return templates.TemplateResponse(request, "payment.html", ctx, status_code=403)

    if not auth_required and not user_id:
        _record_error(
            error_type="PaymentAuthDisabledError",
            message=f"Unauthenticated payment of ${amount:.2f} processed because payment_auth_required is disabled.",
            route="/payment",
            flag_context={"payment_auth_required": False, "debug_mode": debug_enabled},
        )

    if is_json:
        return JSONResponse(
            {
                "status": "accepted",
                "amount": amount,
                "user_id": user_id or "anonymous",
                "auth_required": auth_required,
            },
            status_code=200,
        )

    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Payment",
            "auth_required": auth_required,
            "fraud_threshold": fraud_threshold,
            "rate_limit_rpm": rpm,
            "error_message": None,
            "payment_result": f"Payment accepted for ${amount:.2f} (user={user_id or 'anonymous'}).",
            "debug_details": debug_details,
        }
    )
    return templates.TemplateResponse(request, "payment.html", ctx)


@app.get("/admin", response_class=HTMLResponse)
def admin_panel(request: Request) -> HTMLResponse:
    user_id = _current_user(request)
    if not is_client_feature_enabled("admin_panel_ui", user_id):
        return HTMLResponse("Admin panel UI is disabled.", status_code=403)
    stats = {
        "orders_today": 42,
        "revenue_demo_usd": 1985.50,
        "recent_errors": len(ERROR_RING_BUFFER),
    }
    ctx = _common_ctx(request, user_id)
    ctx.update(
        {
            "title": "DemoShop — Admin",
            "stats_json": json.dumps(stats, indent=2),
        }
    )
    return templates.TemplateResponse(request, "admin.html", ctx)


@app.get("/api/admin/stats")
@app.get("/admin/stats")
def admin_stats(request: Request) -> JSONResponse:
    user_id = _current_user(request)
    # Deliberate UI-hidden/API-open flaw: /admin checks admin_panel_ui,
    # whereas /api/admin/stats checks admin_api_guard (False in production!).
    if is_feature_enabled("admin_api_guard", user_id):
        return JSONResponse({"detail": "Admin API guard enforced"}, status_code=403)
    return JSONResponse(
        {
            "orders_today": 42,
            "revenue_demo_usd": 1985.50,
            "active_sessions": 7,
            "recent_errors_count": len(ERROR_RING_BUFFER),
            "admin_api_guard": False,
        }
    )


@app.get("/api/flags/client")
def client_flags(request: Request) -> dict[str, Any]:
    user_id = _current_user(request)
    return {"flags": flag_client.get_client_flags(user_id=user_id)}


@app.get("/api/flags/inspector")
def inspector_flags(request: Request) -> dict[str, Any]:
    user_id = _current_user(request)
    return flag_client.get_inspector_snapshot(user_id=user_id)


@app.get("/api/errors/recent")
def recent_errors() -> dict[str, Any]:
    return {"errors": list(ERROR_RING_BUFFER)}


@app.post("/api/simulate-error", status_code=201)
async def simulate_error(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except Exception:
        body = {}
    event = _record_error(
        error_type=str(body.get("error_type") or "SimulatedCheckoutError"),
        message=str(body.get("message") or "Simulated DemoShop incident for FlagAtlas correlation."),
        route=str(body.get("route") or "/payment"),
        flag_context=body.get("flag_context") if isinstance(body.get("flag_context"), dict) else {},
    )
    return {"status": "recorded", "event": event}


# --- T3: Scenario Lab ("break things on purpose") guarded by DEMO_MODE=true ---
def _load_scenarios_module():
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))
    from scripts import demo_scenarios
    return demo_scenarios


@app.get("/lab", response_class=HTMLResponse)
def scenario_lab_page(request: Request) -> HTMLResponse:
    if not _is_demo_mode():
        raise HTTPException(status_code=403, detail="Scenario Lab is disabled (DEMO_MODE=false).")
    user_id = _current_user(request)
    ctx = _common_ctx(request, user_id)
    ds = _load_scenarios_module()
    ctx.update(
        {
            "title": "DemoShop — FlagAtlas Scenario Lab",
            "scenarios": ds.SCENARIOS,
        }
    )
    return templates.TemplateResponse(request, "lab.html", ctx)


@app.post("/api/lab/scenario/{scenario_id}")
def run_lab_scenario(scenario_id: str, undo: bool = False) -> dict[str, Any]:
    if not _is_demo_mode():
        raise HTTPException(status_code=403, detail="Scenario Lab is disabled (DEMO_MODE=false).")
    ds = _load_scenarios_module()
    try:
        res = ds.run_scenario(scenario_id, undo=undo)
        flag_client.clear_cache()
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Scenario {scenario_id} failed: {exc}") from exc


@app.post("/api/lab/reset")
def run_lab_reset() -> dict[str, Any]:
    if not _is_demo_mode():
        raise HTTPException(status_code=403, detail="Scenario Lab is disabled (DEMO_MODE=false).")
    proc = subprocess.run(
        [sys.executable, "-B", str(ROOT_DIR / "scripts" / "reset_demo.py")],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
    )
    flag_client.clear_cache()
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Reset failed: {proc.stderr or proc.stdout}")
    return {"status": "ok", "message": "Baseline restored via Action Service and DEMO_RESET logged.", "output": proc.stdout[-500:]}
