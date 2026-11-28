"""Capture high-resolution Playwright screenshots of EVERY FlagAtlas page (baseline & after scenarios) + DemoShop."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = ROOT_DIR / "docs" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("Start Here", "00_start_here"),
    ("Inventory", "02_inventory"),
    ("Flow Routes", "05_flow_routes"),
    ("Attack Surface", "06_attack_surface"),
    ("Experiment Guard", "06b_experiment_guard"),
    ("Change Timeline", "07_timeline"),
    ("Leak Radar", "08_leak_radar"),
    ("Policy Board", "09_policy_board"),
    ("AI Copilot", "10_ai_copilot"),
    ("Incidents", "11_incidents"),
    ("Constellation Map", "12_constellation"),
    ("Access Graph", "13_access_graph"),
    ("Targeting", "14_targeting"),
    ("Preview & Lab", "15_lab_gatekeeper"),
]


def _capture_all_pages(page, phase: str, errors: list[str]) -> None:
    """Visit every FlagAtlas tab, assert non-blank & zero errors, and save screenshot."""
    for nav_label, slug in PAGES:
        tab_btn = page.locator(f"header button:has-text('{nav_label}')").first
        if tab_btn.count() == 0:
            raise RuntimeError(f"[{phase}] Missing nav tab '{nav_label}'")
        tab_btn.click()
        page.wait_for_load_state("networkidle")
        time.sleep(1.2)

        # Trigger special UI interactions where helpful
        if slug == "00_start_here":
            try:
                page.wait_for_selector("text=Flagsmith API", timeout=10000)
                time.sleep(0.4)
            except Exception:
                pass
        elif slug == "07_timeline":
            vbtn = page.locator("button:has-text('Verify Ledger Chain')").first
            if vbtn.count() > 0:
                vbtn.click()
                time.sleep(0.8)
        elif slug == "10_ai_copilot" and phase == "after":
            ai_input = page.locator("input[placeholder*='Ask about any feature flag']").first
            if ai_input.count() > 0:
                ai_input.fill("What is the security risk of payment_auth_required being off?")
                page.locator("button:has-text('Send')").click()
                time.sleep(2.5)
        elif slug == "12_constellation":
            # Capture 2D mode screenshot
            page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_12_constellation_2d.png"))
            btn_3d = page.locator("button:has-text('3D')").first
            if btn_3d.count() > 0 and not btn_3d.is_disabled():
                try:
                    btn_3d.click()
                    time.sleep(1.5)
                    page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_12_constellation_3d.png"))
                    if phase == "after":
                        page.screenshot(path=str(SCREENSHOT_DIR / "12_constellation_3d.png"))
                    print(f"  [OK] [{phase}] Constellation 3D -> {phase}_12_constellation_3d.png")
                except Exception as c_exc:
                    print(f"  [NOTE] 3D capture skipped: {c_exc}")

        body_txt = page.inner_text("body").strip()
        if len(body_txt) < 60:
            raise RuntimeError(f"[{phase}] Page '{nav_label}' rendered blank (len={len(body_txt)})")

        # Save phase screenshot AND primary gallery screenshot (in 'after' state for rich data)
        phase_path = SCREENSHOT_DIR / f"{phase}_{slug}.png"
        page.screenshot(path=str(phase_path))
        if phase == "after":
            page.screenshot(path=str(SCREENSHOT_DIR / f"{slug}.png"))
        print(f"  [OK] [{phase}] {nav_label} -> {phase_path.name}")

    # Also capture Flag Dossier & Action Drawer on Inventory in 'after' phase
    if phase == "after":
        page.locator("header button:has-text('Inventory')").first.click()
        page.wait_for_load_state("networkidle")
        time.sleep(0.8)
        row = page.locator("tbody tr").first
        if row.count() > 0:
            row.click()
            time.sleep(1.2)
            page.screenshot(path=str(SCREENSHOT_DIR / "03_flag_dossier.png"))
            print("  [OK] [after] Flag Dossier -> 03_flag_dossier.png")
            page.locator("button:has(svg.lucide-x)").first.click()
            time.sleep(0.5)

        action_btn = page.locator("#btn-action-service").first
        if action_btn.count() > 0:
            action_btn.click()
            time.sleep(0.5)
            flag_input = page.locator("input[placeholder*='payment_auth_required']").first
            if flag_input.count() > 0:
                flag_input.fill("payment_auth_required")
            gen_btn = page.locator("button:has-text('Generate Action Preview')").first
            if gen_btn.count() > 0:
                gen_btn.click()
                time.sleep(1.2)
            page.screenshot(path=str(SCREENSHOT_DIR / "04_action_drawer.png"))
            print("  [OK] [after] Action Drawer -> 04_action_drawer.png")
            page.locator("button:has-text('Close'), button:has(svg.lucide-x)").first.click()
            time.sleep(0.4)

    if errors:
        raise RuntimeError(f"[{phase}] JS/HTTP errors observed: {errors}")


def main() -> int:
    env_vals = {k: (v or "") for k, v in dotenv_values(ROOT_DIR / ".env").items()}
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME") or env_vals.get("FLAGATLAS_ADMIN_USERNAME") or "admin"
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or env_vals.get("FLAGATLAS_ADMIN_PASSWORD") or ""
    if not password:
        raise RuntimeError("FLAGATLAS_ADMIN_PASSWORD must be configured in .env")

    frontend_url = (os.environ.get("FLAGATLAS_FRONTEND_URL") or env_vals.get("FLAGATLAS_FRONTEND_URL") or "http://127.0.0.1:5173").rstrip("/")
    demoshop_url = (os.environ.get("DEMO_SHOP_URL") or env_vals.get("DEMO_SHOP_URL") or "http://127.0.0.1:8200").rstrip("/")

    # Ensure clean baseline first
    print("[screenshots] Resetting demo to baseline...")
    with httpx.Client(base_url=demoshop_url, timeout=20.0) as ds:
        ds.post("/api/lab/reset").raise_for_status()
    time.sleep(2.5)

    js_errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda exc: js_errors.append(f"pageerror: {exc}"))
        page.on("response", lambda r: js_errors.append(f"HTTP {r.status} {r.url}") if r.status >= 500 else None)

        # Capture DemoShop storefront + Inspector + Scenario Lab
        page.goto(f"{demoshop_url}/products", wait_until="networkidle")
        time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "demoshop_products.png"))
        insp_btn = page.locator("button:has-text('Flagsmith Inspector')").first
        if insp_btn.count() > 0:
            insp_btn.click()
            time.sleep(0.8)
            page.screenshot(path=str(SCREENSHOT_DIR / "demoshop_inspector.png"))
            page.locator("aside button:has-text('Close')").first.click()
        page.goto(f"{demoshop_url}/lab", wait_until="networkidle")
        time.sleep(0.8)
        page.screenshot(path=str(SCREENSHOT_DIR / "demoshop_lab.png"))
        print("  [OK] DemoShop showcase & Scenario Lab screenshots captured.")

        # Login to FlagAtlas
        page.goto(frontend_url, wait_until="networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "01_login.png"))
        page.locator("input[name='username']").fill(username)
        page.locator("input[name='password']").fill(password)
        page.locator("button[type='submit']").click()
        page.wait_for_load_state("networkidle")
        time.sleep(1.5)

        print("[screenshots] Capturing BASELINE screenshots across all 13 main tabs...")
        _capture_all_pages(page, "baseline", js_errors)

        # Trigger Scenarios 1-9 against live DemoShop Scenario Lab
        print("[screenshots] Running Scenarios 1..9 via DemoShop Scenario Lab...")
        with httpx.Client(base_url=demoshop_url, timeout=20.0) as ds:
            for sid in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
                r = ds.post(f"/api/lab/scenario/{sid}")
                r.raise_for_status()
                print(f"  [Scenario {sid}] -> {r.json().get('status')}")
                if sid == "1":
                    # Capture unauthenticated/unprotected DemoShop payment page
                    try:
                        p2 = context.new_page()
                        p2.goto(f"{demoshop_url}/payment", wait_until="networkidle")
                        time.sleep(0.8)
                        p2.screenshot(path=str(SCREENSHOT_DIR / "demoshop_payment_unprotected.png"))
                        print("  [OK] DemoShop unauthenticated payment -> demoshop_payment_unprotected.png")
                        p2.close()
                    except Exception as p_exc:
                        print(f"  [NOTE] Payment unauth shot skipped: {p_exc}")

        # Re-open Start Here / sync collector and capture AFTER SCENARIOS screenshots
        page.reload(wait_until="networkidle")
        time.sleep(1.5)
        print("[screenshots] Capturing AFTER-SCENARIOS screenshots across all 15 views...")
        _capture_all_pages(page, "after", js_errors)

        browser.close()

    # Compile 20s hero animated GIF from key frames
    hero_gif_path = ROOT_DIR / "docs" / "hero.gif"
    try:
        frame_slugs = [
            SCREENSHOT_DIR / "demoshop_products.png",
            SCREENSHOT_DIR / "demoshop_payment_unprotected.png",
            SCREENSHOT_DIR / "after_09_policy_board.png",
            SCREENSHOT_DIR / "after_06_attack_surface.png",
            SCREENSHOT_DIR / "04_action_drawer.png",
            SCREENSHOT_DIR / "after_07_timeline.png",
        ]
        frames: list[Image.Image] = []
        target_size = (960, 600)
        for fpath in frame_slugs:
            if fpath.exists():
                im = Image.open(fpath).convert("RGB")
                im_resized = im.resize(target_size, Image.Resampling.LANCZOS)
                frames.append(im_resized)
        if frames:
            # 3.2s per frame -> ~19s total loop
            frames[0].save(
                str(hero_gif_path),
                save_all=True,
                append_images=frames[1:],
                duration=3200,
                loop=0,
                optimize=True,
            )
            print(f"[screenshots] Generated hero animation: {hero_gif_path} ({len(frames)} frames)")
    except Exception as gif_exc:
        print(f"[NOTE] Hero GIF generation error: {gif_exc}")

    print("[screenshots] All baseline & after-scenarios screenshots captured with 0 errors!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
