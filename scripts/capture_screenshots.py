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
SCREENSHOT_DIR = ROOT_DIR / "demo_video" / "build" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

TABS = [
    ("start", "00_start_here", "Start Here"),
    ("inventory", "02_inventory", "Inventory"),
    ("flow", "05_flow_routes", "Flow Routes"),
    ("attack", "06_attack_surface", "Attack Surface"),
    ("experiments", "06b_experiment_guard", "Experiment Guard"),
    ("timeline", "07_timeline", "Change Timeline"),
    ("leaks", "08_leak_radar", "Leak Radar"),
    ("policy", "09_policy_board", "Policy Board"),
    ("ai", "10_ai_copilot", "AI Copilot"),
    ("incidents", "11_incidents", "Incidents"),
    ("constellation", "12_constellation", "Constellation Map"),
    ("access", "13_access_graph", "Access Graph"),
    ("targeting", "14_targeting", "Targeting"),
    ("lab", "15_lab_gatekeeper", "Preview & Lab"),
]


def _capture_all_pages(page, phase: str, errors: list[str]) -> None:
    """Visit every FlagAtlas tab, assert non-blank & zero errors, and save crisp screenshot."""
    for tab_id, slug, label in TABS:
        tab_btn = page.locator(f"#nav-tab-{tab_id}, header button:has-text('{label}')").first
        if tab_btn.count() == 0:
            raise RuntimeError(f"[{phase}] Missing nav tab for '{tab_id}'")
        tab_btn.click()
        page.wait_for_load_state("networkidle")
        time.sleep(1.2)

        if slug == "00_start_here":
            try:
                page.wait_for_selector("text=Flagsmith API", timeout=10000)
                time.sleep(0.5)
            except Exception:
                pass

        elif slug == "05_flow_routes":
            # 1. Capture default Diagram View
            page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_05_flow_routes_diagram.png"))
            if phase == "after":
                page.screenshot(path=str(SCREENSHOT_DIR / "05_flow_routes_diagram.png"))

            # 2. Toggle to Interactive Canvas
            interactive_toggle = page.locator("button:has-text('Interactive Canvas')").first
            if interactive_toggle.count() > 0:
                interactive_toggle.click()
                time.sleep(1.2)
                page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_05_flow_routes_interactive.png"))
                if phase == "after":
                    page.screenshot(path=str(SCREENSHOT_DIR / "05_flow_routes_interactive.png"))
                # Switch back to diagram
                diag_toggle = page.locator("button:has-text('Diagram View')").first
                if diag_toggle.count() > 0:
                    diag_toggle.click()
                    time.sleep(0.5)

        elif slug == "06_attack_surface":
            # 1. Capture default Diagram View
            page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_06_attack_surface_diagram.png"))
            if phase == "after":
                page.screenshot(path=str(SCREENSHOT_DIR / "06_attack_surface_diagram.png"))

            # 2. Toggle to Interactive Canvas
            interactive_toggle = page.locator("button:has-text('Interactive Canvas')").first
            if interactive_toggle.count() > 0:
                interactive_toggle.click()
                time.sleep(1.2)
                page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_06_attack_surface_interactive.png"))
                if phase == "after":
                    page.screenshot(path=str(SCREENSHOT_DIR / "06_attack_surface_interactive.png"))
                diag_toggle = page.locator("button:has-text('Diagram View')").first
                if diag_toggle.count() > 0:
                    diag_toggle.click()
                    time.sleep(0.5)

        elif slug == "07_timeline":
            vbtn = page.locator("button:has-text('Verify Ledger Chain')").first
            if vbtn.count() > 0:
                vbtn.click()
                time.sleep(0.8)

        elif slug == "10_ai_copilot" and phase == "after":
            ai_input = page.locator("input[placeholder*='Ask about any feature flag']").first
            if ai_input.count() > 0:
                ai_input.fill("What is the security risk of payment_auth_required being off?")
                page.locator("button:has-text('Send')").first.click()
                time.sleep(2.5)

        elif slug == "12_constellation":
            # 1. 3D view (Default)
            time.sleep(1.5)
            page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_12_constellation_3d.png"))
            if phase == "after":
                page.screenshot(path=str(SCREENSHOT_DIR / "12_constellation_3d.png"))

            # 2. 2D view
            btn_2d = page.locator("button:has-text('2D')").first
            if btn_2d.count() > 0:
                btn_2d.click()
                time.sleep(1.2)
                page.screenshot(path=str(SCREENSHOT_DIR / f"{phase}_12_constellation_2d.png"))
                if phase == "after":
                    page.screenshot(path=str(SCREENSHOT_DIR / "12_constellation_2d.png"))
                # Switch back
                btn_3d = page.locator("button:has-text('3D')").first
                if btn_3d.count() > 0:
                    btn_3d.click()
                    time.sleep(0.5)

        body_txt = page.inner_text("body").strip()
        if len(body_txt) < 50:
            raise RuntimeError(f"[{phase}] Page '{tab_id}' rendered blank (len={len(body_txt)})")

        # Save phase screenshot and canonical screenshot
        phase_path = SCREENSHOT_DIR / f"{phase}_{slug}.png"
        page.screenshot(path=str(phase_path))
        if phase == "after":
            page.screenshot(path=str(SCREENSHOT_DIR / f"{slug}.png"))
        print(f"  [OK] [{phase}] {tab_id} -> {phase_path.name}")

    # Special captures in 'after' phase: Mega Menu, Command Palette, Dossier, Action Drawer
    if phase == "after":
        # 1. Mega Menu Open
        observe_menu = page.locator("nav button:has-text('Observe')").first
        if observe_menu.count() > 0:
            observe_menu.hover()
            time.sleep(0.6)
            page.screenshot(path=str(SCREENSHOT_DIR / "01_mega_menu.png"))
            print("  [OK] [after] Mega Menu -> 01_mega_menu.png")
            page.mouse.move(0, 0)
            time.sleep(0.3)

        # 2. Command Palette Open
        cmd_btn = page.locator("button[title*='Quick Finder'], button:has-text('Search...')").first
        if cmd_btn.count() > 0:
            cmd_btn.click()
            time.sleep(0.5)
            cmd_input = page.locator("[cmdk-input]").first
            if cmd_input.count() > 0:
                cmd_input.fill("payment")
                time.sleep(0.5)
            page.screenshot(path=str(SCREENSHOT_DIR / "02_command_palette.png"))
            print("  [OK] [after] Command Palette -> 02_command_palette.png")
            page.keyboard.press("Escape")
            time.sleep(0.3)

        # 3. Flag Dossier
        page.locator("#nav-tab-inventory").first.click()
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

        # 4. Action Drawer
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
    with httpx.Client(base_url=demoshop_url, timeout=120.0) as ds:
        ds.post("/api/lab/reset").raise_for_status()
    time.sleep(2.5)

    js_errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # device_scale_factor: 2 guarantees crisp retina screenshots
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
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

        print("[screenshots] Capturing BASELINE screenshots across all views...")
        _capture_all_pages(page, "baseline", js_errors)

        # Trigger Scenarios 1-9 against live DemoShop Scenario Lab
        print("[screenshots] Running Scenarios 1..9 via DemoShop Scenario Lab...")
        with httpx.Client(base_url=demoshop_url, timeout=60.0) as ds:
            for sid in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
                r = ds.post(f"/api/lab/scenario/{sid}")
                r.raise_for_status()
                print(f"  [Scenario {sid}] -> {r.json().get('status')}")
                if sid == "1":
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
        print("[screenshots] Capturing AFTER-SCENARIOS screenshots across all views...")
        _capture_all_pages(page, "after", js_errors)

        browser.close()

    print("[screenshots] All screenshots refreshed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
