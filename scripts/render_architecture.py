"""Render docs/architecture.mmd into docs/architecture.svg and docs/architecture.png (offline, width >= 2000px)."""

from __future__ import annotations

import sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
MMD_FILE = ROOT_DIR / "docs" / "architecture.mmd"
SVG_FILE = ROOT_DIR / "docs" / "architecture.svg"
PNG_FILE = ROOT_DIR / "docs" / "architecture.png"
LOCAL_MERMAID_JS = ROOT_DIR / "frontend" / "node_modules" / "mermaid" / "dist" / "mermaid.min.js"

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <script>
{mermaid_js}
  </script>
  <style>
    body {{
      background-color: #06080F;
      margin: 0;
      padding: 40px;
      display: flex;
      justify-content: center;
      align-items: center;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    }}
    .mermaid-container {{
      background: #0B1020;
      padding: 36px 48px;
      border-radius: 16px;
      border: 1px solid rgba(255, 255, 255, 0.12);
      box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.8), 0 0 40px rgba(0, 229, 255, 0.05);
      min-width: 1400px;
    }}
    .mermaid svg {{
      width: 100% !important;
      height: auto !important;
    }}
  </style>
</head>
<body>
  <div class="mermaid-container">
    <div class="mermaid">
{mermaid_code}
    </div>
  </div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      securityLevel: 'strict',
      theme: 'dark',
      themeVariables: {{
        darkMode: true,
        background: '#0B1020',
        primaryColor: '#111833',
        primaryTextColor: '#EAF0FF',
        primaryBorderColor: '#00E5FF',
        lineColor: '#8FA0C4',
        secondaryColor: '#111833',
        tertiaryColor: '#06080F',
        fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
        fontSize: '14px'
      }}
    }});
  </script>
</body>
</html>
"""


def render() -> tuple[Path, Path]:
    if not MMD_FILE.exists():
        raise FileNotFoundError(f"{MMD_FILE} does not exist")
    if not LOCAL_MERMAID_JS.exists():
        raise FileNotFoundError(f"Local offline mermaid script not found at {LOCAL_MERMAID_JS}")

    code = MMD_FILE.read_text(encoding="utf-8").strip()
    mermaid_js = LOCAL_MERMAID_JS.read_text(encoding="utf-8")
    html_content = HTML_TEMPLATE.format(mermaid_js=mermaid_js, mermaid_code=code)

    runtime_dir = ROOT_DIR / ".runtime"
    runtime_dir.mkdir(exist_ok=True)
    temp_html = runtime_dir / "render_arch.html"
    temp_html.write_text(html_content, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # device_scale_factor: 2 guarantees crisp high-DPI rendering and >= 2000px width
        page = browser.new_page(viewport={"width": 2400, "height": 1600}, device_scale_factor=2)
        page.goto(temp_html.as_uri(), wait_until="load")
        page.wait_for_selector(".mermaid svg", timeout=20000)

        svg_el = page.locator(".mermaid svg").first
        svg_content = svg_el.evaluate("el => el.outerHTML")
        SVG_FILE.write_text(svg_content, encoding="utf-8")
        print(f"[OK] Rendered SVG: {SVG_FILE} ({len(svg_content)} bytes)")

        container = page.locator(".mermaid-container")
        container.screenshot(path=str(PNG_FILE), omit_background=False)
        print(f"[OK] Rendered PNG: {PNG_FILE}")

        browser.close()

    temp_html.unlink(missing_ok=True)

    # Verify PNG dimensions
    with Image.open(PNG_FILE) as img:
        width, height = img.size
        print(f"[VERIFY] Architecture PNG size: {width} x {height} px")
        if width < 2000:
            raise ValueError(f"Architecture PNG width {width}px is less than required 2000px!")

    return SVG_FILE, PNG_FILE


def main() -> int:
    try:
        render()
        return 0
    except Exception as exc:
        print(f"Error rendering architecture: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
