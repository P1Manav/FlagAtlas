"""Record FlagAtlas V6 cinematic hero GIF (20s, optimized for < 8MB) via Playwright and Pillow."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from dotenv import dotenv_values
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
GIF_PATH = ROOT_DIR / "docs" / "hero.gif"
FRAMES_DIR = ROOT_DIR / ".runtime" / "hero_frames"
FRAMES_DIR.mkdir(parents=True, exist_ok=True)


def main() -> int:
    env_vals = {k: (v or "") for k, v in dotenv_values(ROOT_DIR / ".env").items()}
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME") or env_vals.get("FLAGATLAS_ADMIN_USERNAME") or "admin"
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or env_vals.get("FLAGATLAS_ADMIN_PASSWORD") or ""
    frontend_url = (os.environ.get("FLAGATLAS_FRONTEND_URL") or env_vals.get("FLAGATLAS_FRONTEND_URL") or "http://127.0.0.1:5173").rstrip("/")

    frames: list[Image.Image] = []
    frame_idx = 0

    def capture_frame(page, repeat: int = 1):
        nonlocal frame_idx
        fpath = FRAMES_DIR / f"frame_{frame_idx:04d}.png"
        page.screenshot(path=str(fpath))
        with Image.open(fpath) as img:
            # Resize from 1280x720 to 960x540 for crisp web viewing under 8MB
            resized = img.resize((960, 540), Image.Resampling.LANCZOS)
            quantized = resized.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
            for _ in range(repeat):
                frames.append(quantized.copy())
        fpath.unlink(missing_ok=True)
        frame_idx += 1

    print("[hero_gif] Launching browser to record 20s hero walkthrough...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        page = context.new_page()

        # Login
        page.goto(frontend_url, wait_until="networkidle")
        if page.locator("input[type='password']").count() > 0:
            page.locator("input[name='username']").fill(username)
            page.locator("input[name='password']").fill(password)
            page.locator("button[type='submit']").click()
            page.wait_for_selector("#nav-tab-start, #nav-tab-inventory, nav", timeout=10000)

        # 0-4s: Start Here hero (3D globe rotates, cursor sweeps across posture stats)
        page.locator("#nav-tab-start").first.click()
        page.wait_for_load_state("networkidle")
        time.sleep(1.0)
        print("  [0-4s] Recording Start Here hero...")
        for i in range(12):
            # Move mouse across hero
            angle = (i / 12.0) * 360
            page.mouse.move(640 + int(150 * (i / 12)), 250 + int(50 * (i % 3)))
            capture_frame(page, repeat=2)
            time.sleep(0.1)

        # 4-7s: Hover Observe mega-menu, click Flow Routes
        print("  [4-7s] Hovering Observe mega-menu & navigating to Flow Routes...")
        observe_menu = page.locator("nav button:has-text('Observe')").first
        if observe_menu.count() > 0:
            observe_menu.hover()
            capture_frame(page, repeat=5)
            time.sleep(0.3)

        flow_item = page.locator("#nav-tab-flow, #mega-tab-flow, button:has-text('Flow Routes')").first
        flow_item.click()
        page.wait_for_selector("svg, .mermaid", timeout=10000)
        capture_frame(page, repeat=4)

        # 7-11s: Flow Routes: pan Mermaid diagram, toggle to Interactive Canvas, click a route
        print("  [7-11s] Flow Routes: Pan diagram & toggle Interactive Canvas...")
        for _ in range(4):
            capture_frame(page, repeat=2)
            time.sleep(0.1)

        interactive_btn = page.locator("button:has-text('Interactive Canvas')").first
        if interactive_btn.count() > 0:
            interactive_btn.click()
            time.sleep(1.0)
            capture_frame(page, repeat=6)

        # Click a node in React Flow
        rf_node = page.locator(".react-flow__node").first
        if rf_node.count() > 0:
            try:
                rf_node.click(force=True, timeout=3000)
            except Exception:
                pass
            time.sleep(0.5)
            capture_frame(page, repeat=4)

        # 11-14s: Attack Surface: show 3 columns, click flaw card
        print("  [11-14s] Attack Surface: 3-tier perimeter & flaw inspector...")
        attack_tab = page.locator("#nav-tab-attack").first
        attack_tab.click()
        page.wait_for_selector("h1:has-text('Attack Surface')", timeout=10000)
        time.sleep(1.0)
        for _ in range(6):
            capture_frame(page, repeat=2)
            time.sleep(0.1)

        # 14-17s: Constellation 3D: rotate starfield, click star
        print("  [14-17s] Constellation 3D: WebGL starfield...")
        const_tab = page.locator("#nav-tab-constellation").first
        const_tab.click()
        page.wait_for_selector("canvas", timeout=15000)
        time.sleep(1.2)
        for i in range(8):
            page.mouse.move(500 + i * 25, 350 + (i % 2) * 20)
            capture_frame(page, repeat=2)
            time.sleep(0.1)

        # 17-20s: Open Command Palette (Cmd+K), type "payment", open Action Drawer
        print("  [17-20s] Command Palette & Action Drawer...")
        cmd_btn = page.locator("button[title*='Quick Finder'], button:has-text('Search...')").first
        if cmd_btn.count() > 0:
            cmd_btn.click()
            time.sleep(0.5)
            cmd_input = page.locator("[cmdk-input]").first
            if cmd_input.count() > 0:
                cmd_input.fill("payment")
                time.sleep(0.4)
                capture_frame(page, repeat=4)
            page.keyboard.press("Escape")
            time.sleep(0.3)

        action_btn = page.locator("#btn-action-service").first
        if action_btn.count() > 0:
            action_btn.click()
            time.sleep(0.8)
            capture_frame(page, repeat=6)
            close_btn = page.locator("button:has(svg.lucide-x)").first
            if close_btn.count() > 0:
                close_btn.click()
                time.sleep(0.3)

        browser.close()

    print(f"[hero_gif] Compiling {len(frames)} frames into {GIF_PATH} ...")
    if frames:
        frames[0].save(
            GIF_PATH,
            save_all=True,
            append_images=frames[1:],
            optimize=True,
            duration=100,  # 10 fps
            loop=0,
        )
        gif_size = GIF_PATH.stat().st_size
        print(f"[OK] Rendered {GIF_PATH.name}: {gif_size / (1024 * 1024):.2f} MB ({len(frames)} frames)")
    else:
        print("Error: No frames captured!")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
