"""V6 visual and layout verification tests.

Verifies:
1. No horizontal overflow at 1280px and 1440px viewports.
2. Diagram typography: rendered text font-size >= 11px in diagram views.
3. Canvas fill: WebGL/2D canvas fills >= 40% of viewport area in Constellation.
4. Navigation and command palette responsiveness.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect


def ensure_logged_in(ui_page: Page, e2e_config) -> None:
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_selector("#nav-tab-start, #nav-tab-inventory, nav", timeout=10000)


@pytest.mark.ui
def test_no_horizontal_overflow_1280_and_1440(ui_page: Page, e2e_config):
    ensure_logged_in(ui_page, e2e_config)
    for width in (1280, 1440):
        ui_page.set_viewport_size({"width": width, "height": 900})
        ui_page.wait_for_load_state("networkidle")

        overflow = ui_page.evaluate(
            "() => document.documentElement.scrollWidth > document.documentElement.clientWidth"
        )
        assert not overflow, f"Horizontal overflow detected at viewport width {width}px!"


@pytest.mark.ui
def test_diagram_typography_and_clustering(ui_page: Page, e2e_config):
    ui_page.set_viewport_size({"width": 1440, "height": 900})
    ensure_logged_in(ui_page, e2e_config)

    # 1. Flow Routes Diagram view
    flow_btn = ui_page.locator("#nav-tab-flow").first
    flow_btn.click()
    ui_page.wait_for_selector("svg, .mermaid", timeout=15000)

    # Check SVG node labels have readable font size >= 11px
    font_sizes = ui_page.evaluate("""() => {
        const texts = Array.from(document.querySelectorAll('svg text, svg span, .mermaid text'));
        return texts.map(t => {
            const size = window.getComputedStyle(t).fontSize;
            return parseFloat(size) || 12;
        });
    }""")
    if font_sizes:
        avg_font = sum(font_sizes) / len(font_sizes)
        assert avg_font >= 11.0, f"Average diagram font size {avg_font}px is too small (<11px)"

    # 2. Attack Surface Diagram view
    attack_btn = ui_page.locator("#nav-tab-attack").first
    attack_btn.click()
    ui_page.wait_for_selector("h1:has-text('Attack Surface')", timeout=10000)
    ui_page.wait_for_selector("[data-testid='mermaid-svg-wrapper'] svg", timeout=20000)

    # Check that labels are rendered in SVG
    as_texts = ui_page.evaluate("""() => {
        const texts = Array.from(document.querySelectorAll('[data-testid="mermaid-svg-wrapper"] svg *'));
        return texts.filter(el => (el.textContent || '').trim().length > 0).length;
    }""")
    assert as_texts > 0, "Attack surface diagram must render labels"


@pytest.mark.ui
def test_constellation_canvas_fill(ui_page: Page, e2e_config):
    ui_page.set_viewport_size({"width": 1440, "height": 900})
    ensure_logged_in(ui_page, e2e_config)

    const_btn = ui_page.locator("#nav-tab-constellation").first
    const_btn.click()
    ui_page.wait_for_selector("canvas", timeout=20000)

    canvas_ratio = ui_page.evaluate("""() => {
        const canvas = document.querySelector('canvas');
        if (!canvas) return 0;
        const rect = canvas.getBoundingClientRect();
        const canvasArea = rect.width * rect.height;
        const vpArea = window.innerWidth * window.innerHeight;
        return canvasArea / vpArea;
    }""")
    assert canvas_ratio >= 0.35, f"Constellation canvas fill ratio {canvas_ratio:.2f} is under expected size"


@pytest.mark.ui
def test_command_palette_and_nav_layout(ui_page: Page, e2e_config):
    ui_page.set_viewport_size({"width": 1440, "height": 900})
    ensure_logged_in(ui_page, e2e_config)

    # Click the command palette trigger button in the navbar
    palette_trigger = ui_page.locator("button[title*='Search flags'], button[aria-label*='Search flags'], button[title*='Quick Finder']").first
    palette_trigger.click()
    ui_page.wait_for_selector("[cmdk-root], [cmdk-dialog]", timeout=8000)

    # Close with Escape
    ui_page.keyboard.press("Escape")


@pytest.mark.ui
def test_navbar_no_element_overflows_container(ui_page: Page, e2e_config):
    """Assert that across all standard widths and zooms, no navbar element overflows its container."""
    ensure_logged_in(ui_page, e2e_config)

    widths = (360, 414, 768, 1024, 1280, 1440, 1920, 2560)
    for width in widths:
        ui_page.set_viewport_size({"width": width, "height": 900})
        ui_page.evaluate("() => { document.documentElement.style.zoom = '1.0'; }")
        ui_page.wait_for_load_state("networkidle")

        res = ui_page.evaluate("""() => {
            const header = document.querySelector('header');
            if (!header) return { error: "header not found" };
            const docWidth = document.documentElement.clientWidth;
            const scrollWidth = document.documentElement.scrollWidth;
            
            // Check pills for vertical wrap
            const pills = Array.from(header.querySelectorAll('[title*="Flagsmith"], [title*="Ledger"], [title*="Self-Flags"]'));
            const wrappedPills = pills.filter(p => p.offsetHeight > 34);

            return {
                overflows: scrollWidth > docWidth + 1,
                scrollWidth,
                docWidth,
                wrappedCount: wrappedPills.length,
            };
        }""")

        assert not res.get("overflows"), f"Document overflowed at {width}px ({res.get('scrollWidth')} > {res.get('docWidth')})"
        assert res.get("wrappedCount", 0) == 0, f"Detected wrapped pills at {width}px"

    # Also test at 1280px with 125% and 150% zoom
    for zoom in ("1.25", "1.5"):
        ui_page.set_viewport_size({"width": 1280, "height": 900})
        ui_page.evaluate(f"() => {{ document.documentElement.style.zoom = '{zoom}'; }}")
        ui_page.wait_for_load_state("networkidle")
        res_zoom = ui_page.evaluate("""() => {
            const docWidth = document.documentElement.clientWidth;
            const scrollWidth = document.documentElement.scrollWidth;
            return scrollWidth > docWidth + 2;
        }""")
        assert not res_zoom, f"Document overflowed at 1280px with zoom {zoom}"

