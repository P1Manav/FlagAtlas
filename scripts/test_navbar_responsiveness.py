"""Test Navbar Responsiveness and Viewport/Zoom Overflow.

Tests viewports: 360, 414, 768, 1024, 1280, 1440, 1920, 2560
Tests zoom levels: 67%, 80%, 90%, 100%, 110%, 125%, 150%, 200%
Saves before/after screenshots to demo_video/build/navbar_screenshots/navbar_{before|after}/
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent.parent
SCREENSHOTS_BASE = ROOT_DIR / "demo_video" / "build" / "navbar_screenshots"

VIEWPORT_WIDTHS = [360, 414, 768, 1024, 1280, 1440, 1920, 2560]
ZOOM_LEVELS = [0.67, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0]


def wait_for_server(url: str, timeout: int = 15) -> bool:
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


def run_checks(phase: str) -> int:
    env_vals = {k: (v or "") for k, v in dotenv_values(ROOT_DIR / ".env").items()}
    for k, v in env_vals.items():
        if v and k not in os.environ:
            os.environ[k] = v

    os.environ.setdefault("FLAGATLAS_ENV", "dev")
    os.environ.setdefault("FLAGATLAS_SANDBOX_ALLOWLIST", "127.0.0.1,localhost")

    backend_proc = None
    frontend_proc = None

    try:
        if not wait_for_server("http://127.0.0.1:8100/health", timeout=2):
            print("[navbar_test] Starting backend on 127.0.0.1:8100...")
            backend_proc = subprocess.Popen(
                [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100"],
                cwd=str(ROOT_DIR / "backend"),
                env={**os.environ, "PYTHONPATH": f"{ROOT_DIR / 'backend'};{ROOT_DIR}"},
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if not wait_for_server("http://127.0.0.1:8100/health", timeout=15):
                print("[navbar_test] ERROR: Backend failed to start")
                return 1

        if not wait_for_server("http://127.0.0.1:5173", timeout=2):
            print("[navbar_test] Starting frontend on 127.0.0.1:5173...")
            frontend_proc = subprocess.Popen(
                ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                cwd=str(ROOT_DIR / "frontend"),
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if not wait_for_server("http://127.0.0.1:5173", timeout=20):
                print("[navbar_test] ERROR: Frontend failed to start")
                return 1

        target_dir = SCREENSHOTS_BASE / f"navbar_{phase}"
        target_dir.mkdir(parents=True, exist_ok=True)

        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            # Navigate to frontend
            page.goto("http://127.0.0.1:5173", wait_until="networkidle")

            # Login if on login page
            if page.locator("input[type='password']").count() > 0:
                username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
                password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD", "FlagAtlasDashDemoPass123!")
                page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(username)
                page.locator("input[type='password']").first.fill(password)
                page.locator("button[type='submit']").first.click()
                page.wait_for_selector("header", timeout=10000)
                time.sleep(1.0)

            print(f"\n[navbar_test] Running {phase.upper()} test matrix across viewports and zooms...")
            failures = []

            # 1. Test all Viewport Widths at 100% Zoom
            for width in VIEWPORT_WIDTHS:
                height = 900
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate("() => { document.documentElement.style.zoom = '1.0'; }")
                time.sleep(0.3)

                # Capture screenshot
                shot_path = target_dir / f"width_{width}px_zoom_100pct.png"
                header_elem = page.locator("header")
                if header_elem.count() > 0:
                    header_elem.first.screenshot(path=str(shot_path))
                else:
                    page.screenshot(path=str(shot_path))

                # Check horizontal overflow
                metrics = page.evaluate("""() => {
                    const docWidth = document.documentElement.clientWidth;
                    const scrollWidth = document.documentElement.scrollWidth;
                    const docOverflows = scrollWidth > docWidth + 1;
                    
                    const pills = Array.from(document.querySelectorAll('[title*="Flagsmith"], [title*="Ledger"], [title*="Self-Flags"]'));
                    const multiLinePills = pills.filter(p => p.offsetHeight > 34).map(p => ({
                        text: (p.textContent || '').trim().replace(/\\s+/g, ' '),
                        height: p.offsetHeight
                    }));

                    return {
                        docWidth,
                        scrollWidth,
                        docOverflows,
                        multiLinePills
                    };
                }""")

                if phase == "after":
                    if metrics["docOverflows"]:
                        failures.append(f"Width {width}px: Document overflows horizontally ({metrics['scrollWidth']} > {metrics['docWidth']})")
                    if metrics["multiLinePills"]:
                        for mlp in metrics["multiLinePills"]:
                            failures.append(f"Width {width}px: Multi-line wrapped pill detected: '{mlp['text']}' (height {mlp['height']}px > 34px)")
                else:
                    if metrics["docOverflows"] or metrics["multiLinePills"]:
                        print(f"  [BEFORE FINDING] width={width}px: docOverflow={metrics['docOverflows']}, multiLinePills={metrics['multiLinePills']}")

            # 2. Test Zoom Levels at 1280px (standard laptop width where overflow was observed)
            for zoom in ZOOM_LEVELS:
                width = 1280
                height = 900
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate(f"() => {{ document.documentElement.style.zoom = '{zoom}'; }}")
                time.sleep(0.3)

                shot_path = target_dir / f"width_1280px_zoom_{int(zoom * 100)}pct.png"
                header_elem = page.locator("header")
                if header_elem.count() > 0:
                    header_elem.first.screenshot(path=str(shot_path))
                else:
                    page.screenshot(path=str(shot_path))

                metrics = page.evaluate("""() => {
                    const docWidth = document.documentElement.clientWidth;
                    const scrollWidth = document.documentElement.scrollWidth;
                    const docOverflows = scrollWidth > docWidth + 2;
                    
                    const pills = Array.from(document.querySelectorAll('[title*="Flagsmith"], [title*="Ledger"], [title*="Self-Flags"]'));
                    const multiLinePills = pills.filter(p => p.offsetHeight > 38).map(p => ({
                        text: (p.textContent || '').trim().replace(/\\s+/g, ' '),
                        height: p.offsetHeight
                    }));

                    return {
                        docWidth,
                        scrollWidth,
                        docOverflows,
                        multiLinePills
                    };
                }""")

                if phase == "after":
                    if metrics["docOverflows"]:
                        failures.append(f"Zoom {int(zoom*100)}% at 1280px: Document overflows horizontally ({metrics['scrollWidth']} > {metrics['docWidth']})")
                    if metrics["multiLinePills"]:
                        for mlp in metrics["multiLinePills"]:
                            failures.append(f"Zoom {int(zoom*100)}% at 1280px: Multi-line wrapped pill detected: '{mlp['text']}' (height {mlp['height']}px)")
                else:
                    if metrics["docOverflows"] or metrics["multiLinePills"]:
                        print(f"  [BEFORE FINDING] zoom={int(zoom*100)}%: docOverflow={metrics['docOverflows']}, multiLinePills={metrics['multiLinePills']}")

            # Reset zoom
            page.evaluate("() => { document.documentElement.style.zoom = '1.0'; }")
            browser.close()

            print(f"[navbar_test] Saved {phase.upper()} screenshots to {target_dir}")

            if failures and phase == "after":
                print(f"[navbar_test] FAILED with {len(failures)} layout violation(s):")
                for f in failures:
                    print(f"  - {f}")
                return 1
            else:
                print(f"[navbar_test] {phase.upper()} pass completed.")
                return 0

    finally:
        if backend_proc:
            backend_proc.terminate()
        if frontend_proc:
            frontend_proc.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["before", "after"], default="before")
    args = parser.parse_args()
    sys.exit(run_checks(args.phase))
