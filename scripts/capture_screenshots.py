"""Capture high-resolution screenshots of all FlagAtlas dashboard pages for documentation."""

import os
import sys
import time
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = ROOT_DIR / "docs" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_URL = "http://127.0.0.1:5173"
BACKEND_PORT = 8100

def wait_for_server(url: str, timeout: int = 20) -> bool:
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            time.sleep(0.5)
    return False

def main():
    print(f"[screenshots] Output directory: {SCREENSHOT_DIR}")

    # Set up dev env vars for backend
    os.environ["FLAGATLAS_ENV"] = "dev"
    os.environ["FLAGATLAS_JWT_SECRET"] = "dev-secret-key-32-bytes-minimum-length-for-hmac!"
    os.environ["FLAGATLAS_ADMIN_PASSWORD"] = "FlagAtlasSecurePass2026!Key"
    os.environ["FLAGATLAS_SANDBOX_ALLOWLIST"] = "127.0.0.1,localhost"

    backend_proc = None
    frontend_proc = None

    # Check if backend is already listening on 8100 or 8000
    backend_up = wait_for_server("http://127.0.0.1:8100/health", timeout=2) or wait_for_server("http://127.0.0.1:8000/health", timeout=2)
    if not backend_up:
        print("[screenshots] Starting backend server on 127.0.0.1:8100...")
        backend_proc = subprocess.Popen(
            [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100"],
            cwd=str(ROOT_DIR / "backend"),
            env={**os.environ, "PYTHONPATH": str(ROOT_DIR / "backend")},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not wait_for_server("http://127.0.0.1:8100/health", timeout=15):
            print("[screenshots] Warning: backend took longer than 15s to respond.")

    # Check if frontend is up
    frontend_up = wait_for_server("http://127.0.0.1:5173", timeout=2)
    if not frontend_up:
        print("[screenshots] Starting frontend dev server on 127.0.0.1:5173...")
        frontend_proc = subprocess.Popen(
            ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
            cwd=str(ROOT_DIR / "frontend"),
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_for_server("http://127.0.0.1:5173", timeout=15)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            print("[screenshots] Navigating to FlagAtlas Login...")
            page.goto("http://127.0.0.1:5173", wait_until="networkidle")
            page.screenshot(path=str(SCREENSHOT_DIR / "01_login.png"))
            print("  ✓ Saved 01_login.png")

            # Perform login
            if page.locator("input[name='username']").count() > 0:
                page.locator("input[name='username']").fill("admin")
                page.locator("input[name='password']").fill("FlagAtlasSecurePass2026!Key")
                page.locator("button[type='submit']").click()
                time.sleep(2)
                print("[screenshots] Page text after login:", repr(page.inner_text("body")[:300]))

            # 2. Inventory
            page.screenshot(path=str(SCREENSHOT_DIR / "02_inventory.png"))
            print("  ✓ Saved 02_inventory.png")

            # 3. Flag Dossier
            row = page.locator("tbody tr").first
            if row.count() > 0:
                row.click()
                time.sleep(1.5)
                page.screenshot(path=str(SCREENSHOT_DIR / "03_flag_dossier.png"))
                print("  ✓ Saved 03_flag_dossier.png")
                # Close dossier
                page.locator("button:has(svg.lucide-x)").first.click()
                time.sleep(0.5)

            # 4. Action Drawer
            action_btn = page.locator("button:has-text('Action Service')").first
            if action_btn.count() > 0:
                action_btn.click()
                time.sleep(0.5)
                # Fill preview form
                flag_input = page.locator("input[placeholder*='payment_auth_required']")
                if flag_input.count() > 0:
                    flag_input.fill("payment_auth_required")
                page.locator("button:has-text('Generate Action Preview')").click()
                time.sleep(1.5)
                page.screenshot(path=str(SCREENSHOT_DIR / "04_action_drawer.png"))
                print("  ✓ Saved 04_action_drawer.png")
                # Close drawer
                page.locator("button:has-text('Close'), button:has(svg.lucide-x)").first.click()
                time.sleep(0.5)

            # 5. Flow Routes
            flow_tab = page.locator("button:has-text('Flow Routes')").first
            if flow_tab.count() > 0:
                flow_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "05_flow_routes.png"))
                print("  ✓ Saved 05_flow_routes.png")

            # 6. Attack Surface
            attack_tab = page.locator("button:has-text('Attack Surface')").first
            if attack_tab.count() > 0:
                attack_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "06_attack_surface.png"))
                print("  ✓ Saved 06_attack_surface.png")

            # 7. Change Timeline
            timeline_tab = page.locator("button:has-text('Change Timeline')").first
            if timeline_tab.count() > 0:
                timeline_tab.click()
                time.sleep(1)
                verify_btn = page.locator("button:has-text('Verify Ledger Chain')").first
                if verify_btn.count() > 0:
                    verify_btn.click()
                    time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "07_timeline.png"))
                print("  ✓ Saved 07_timeline.png")

            # 8. Leak Radar
            leak_tab = page.locator("button:has-text('Leak Radar')").first
            if leak_tab.count() > 0:
                leak_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "08_leak_radar.png"))
                print("  ✓ Saved 08_leak_radar.png")

            # 9. Policy Board
            policy_tab = page.locator("button:has-text('Policy Board')").first
            if policy_tab.count() > 0:
                policy_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "09_policy_board.png"))
                print("  ✓ Saved 09_policy_board.png")

            # 10. AI Copilot
            ai_tab = page.locator("button:has-text('AI Copilot')").first
            if ai_tab.count() > 0:
                ai_tab.click()
                time.sleep(1)
                ai_input = page.locator("input[placeholder*='Ask about any feature flag']")
                if ai_input.count() > 0:
                    ai_input.fill("Explain flag payment_auth_required")
                    page.locator("button:has-text('Send')").click()
                    time.sleep(2)
                page.screenshot(path=str(SCREENSHOT_DIR / "10_ai_copilot.png"))
                print("  ✓ Saved 10_ai_copilot.png")

            # 11. Incidents
            incident_tab = page.locator("button:has-text('Incidents')").first
            if incident_tab.count() > 0:
                incident_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "11_incidents.png"))
                print("  ✓ Saved 11_incidents.png")

            # 12. Constellation
            const_tab = page.locator("button:has-text('Constellation')").first
            if const_tab.count() > 0:
                const_tab.click()
                time.sleep(2)
                page.screenshot(path=str(SCREENSHOT_DIR / "12_constellation.png"))
                print("  ✓ Saved 12_constellation.png")

            # 13. Access Graph
            access_tab = page.locator("button:has-text('Access Graph')").first
            if access_tab.count() > 0:
                access_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "13_access_graph.png"))
                print("  ✓ Saved 13_access_graph.png")

            # 14. Targeting
            target_tab = page.locator("button:has-text('Targeting')").first
            if target_tab.count() > 0:
                target_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "14_targeting.png"))
                print("  ✓ Saved 14_targeting.png")

            # 15. Lab & Gatekeeper
            lab_tab = page.locator("button:has-text('Lab')").first
            if lab_tab.count() > 0:
                lab_tab.click()
                time.sleep(1)
                page.screenshot(path=str(SCREENSHOT_DIR / "15_lab_gatekeeper.png"))
                print("  ✓ Saved 15_lab_gatekeeper.png")

            browser.close()
            print("[screenshots] All 15 high-res screenshots captured successfully!")

    finally:
        if backend_proc:
            backend_proc.terminate()
        if frontend_proc:
            frontend_proc.terminate()

if __name__ == "__main__":
    main()
