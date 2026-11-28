"""Render docs/architecture.mmd into docs/architecture.svg and docs/architecture.png."""

from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
MMD_FILE = ROOT_DIR / "docs" / "architecture.mmd"
SVG_FILE = ROOT_DIR / "docs" / "architecture.svg"
PNG_FILE = ROOT_DIR / "docs" / "architecture.png"

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    body {{
      background-color: #0b1120;
      margin: 0;
      padding: 30px;
      display: flex;
      justify-content: center;
      align-items: center;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }}
    .mermaid {{
      background-color: #0f172a;
      padding: 24px;
      border-radius: 12px;
      border: 1px solid #1e293b;
      box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.5);
    }}
  </style>
</head>
<body>
  <div class="mermaid">
{mermaid_code}
  </div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      theme: 'dark',
      themeVariables: {{
        darkMode: true,
        background: '#0f172a',
        primaryColor: '#1e293b',
        primaryTextColor: '#f8fafc',
        primaryBorderColor: '#38bdf8',
        lineColor: '#64748b',
        secondaryColor: '#1e1b4b',
        tertiaryColor: '#0f172a'
      }}
    }});
  </script>
</body>
</html>
"""


def main() -> int:
    if not MMD_FILE.exists():
        print(f"Error: {MMD_FILE} does not exist", file=sys.stderr)
        return 1

    code = MMD_FILE.read_text(encoding="utf-8").strip()
    html_content = HTML_TEMPLATE.format(mermaid_code=code)

    temp_html = ROOT_DIR / ".runtime" / "render_arch.html"
    temp_html.write_text(html_content, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 1200})
        page.goto(temp_html.as_uri(), wait_until="networkidle")
        page.wait_for_selector(".mermaid svg", timeout=15000)

        svg_el = page.locator(".mermaid svg").first
        svg_content = svg_el.evaluate("el => el.outerHTML")
        SVG_FILE.write_text(svg_content, encoding="utf-8")
        print(f"[OK] Rendered SVG: {SVG_FILE} ({len(svg_content)} bytes)")

        box = page.locator(".mermaid").bounding_box()
        if box:
            page.set_viewport_size({"width": int(box["width"] + 60), "height": int(box["height"] + 60)})
        page.locator(".mermaid").screenshot(path=str(PNG_FILE))
        print(f"[OK] Rendered PNG: {PNG_FILE}")

        browser.close()

    temp_html.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
