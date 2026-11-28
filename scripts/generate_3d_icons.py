"""Generate curated self-hosted glossy 3D SVG icons for FlagAtlas in frontend/public/3d-icons/."""

import os
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "frontend" / "public" / "3d-icons"
OUT_DIR.mkdir(parents=True, exist_ok=True)

ICONS = {
    "shield": """
      <path d="M64 16 L104 32 C104 76 64 104 64 104 C64 104 24 76 24 32 Z" fill="url(#grad_primary)" filter="url(#shadow)" />
      <path d="M64 22 L98 36 C98 72 64 96 64 96 C64 96 30 72 30 36 Z" fill="url(#grad_highlight)" opacity="0.85" />
      <path d="M64 36 L84 46 C84 66 64 82 64 82 C64 82 44 66 44 46 Z" fill="url(#grad_inner)" />
      <path d="M64 48 L74 58 L58 74 L54 70" stroke="#FFF" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none" filter="url(#glow)" />
    """,
    "lock": """
      <rect x="34" y="46" width="60" height="52" rx="14" fill="url(#grad_primary)" filter="url(#shadow)" />
      <rect x="38" y="50" width="52" height="44" rx="10" fill="url(#grad_highlight)" opacity="0.8" />
      <path d="M46 46 V32 C46 22 54 14 64 14 C74 14 82 22 82 32 V46" stroke="url(#grad_amber)" stroke-width="12" stroke-linecap="round" fill="none" filter="url(#shadow)" />
      <circle cx="64" cy="70" r="7" fill="#06080F" />
      <path d="M64 76 V84" stroke="#06080F" stroke-width="4" stroke-linecap="round" />
    """,
    "key": """
      <circle cx="44" cy="48" r="24" fill="url(#grad_amber)" filter="url(#shadow)" />
      <circle cx="44" cy="48" r="14" fill="url(#grad_highlight)" />
      <circle cx="44" cy="48" r="7" fill="#0B1020" />
      <path d="M62 58 L98 94 L106 86 L100 80 L108 72 L96 60" stroke="url(#grad_amber)" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" fill="none" filter="url(#shadow)" />
    """,
    "bell": """
      <path d="M64 18 C50 18 42 28 42 46 C42 64 32 74 32 78 C32 82 36 84 40 84 H88 C92 84 96 82 96 78 C96 74 86 64 86 46 C86 28 78 18 64 18 Z" fill="url(#grad_primary)" filter="url(#shadow)" />
      <path d="M52 88 C52 94 57 100 64 100 C71 100 76 94 76 88" stroke="url(#grad_amber)" stroke-width="8" stroke-linecap="round" fill="none" />
      <circle cx="64" cy="14" r="5" fill="url(#grad_amber)" />
    """,
    "chart": """
      <rect x="22" y="66" width="18" height="38" rx="6" fill="url(#grad_primary)" filter="url(#shadow)" />
      <rect x="46" y="44" width="18" height="60" rx="6" fill="url(#grad_highlight)" filter="url(#shadow)" />
      <rect x="70" y="24" width="18" height="80" rx="6" fill="url(#grad_amber)" filter="url(#shadow)" />
      <path d="M26 58 L54 36 L78 16 L102 24" stroke="#FFF" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none" filter="url(#glow)" />
    """,
    "cloud": """
      <path d="M44 84 H88 C98 84 106 76 106 66 C106 58 100 50 92 48 C90 32 78 20 62 20 C48 20 36 30 34 44 C24 46 16 54 16 64 C16 75 24 84 36 84" fill="url(#grad_primary)" filter="url(#shadow)" />
      <ellipse cx="62" cy="46" rx="20" ry="16" fill="url(#grad_highlight)" opacity="0.6" />
      <path d="M48 64 L64 48 L80 64" stroke="url(#grad_amber)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none" />
      <path d="M64 50 V76" stroke="url(#grad_amber)" stroke-width="6" stroke-linecap="round" />
    """,
    "target": """
      <circle cx="64" cy="64" r="46" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="64" cy="64" r="34" fill="url(#grad_highlight)" />
      <circle cx="64" cy="64" r="22" fill="url(#grad_primary)" />
      <circle cx="64" cy="64" r="10" fill="url(#grad_amber)" filter="url(#glow)" />
      <path d="M64 12 V24 M64 104 V116 M12 64 H24 M104 64 H116" stroke="url(#grad_amber)" stroke-width="6" stroke-linecap="round" />
    """,
    "bug": """
      <ellipse cx="64" cy="68" rx="24" ry="28" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="64" cy="38" r="16" fill="url(#grad_amber)" filter="url(#shadow)" />
      <path d="M64 44 V92" stroke="#06080F" stroke-width="4" stroke-linecap="round" />
      <path d="M38 56 L18 50 M38 72 L14 74 M38 86 L18 96 M90 56 L110 50 M90 72 L114 74 M90 86 L110 96" stroke="url(#grad_primary)" stroke-width="6" stroke-linecap="round" />
      <path d="M54 26 L46 14 M74 26 L82 14" stroke="url(#grad_amber)" stroke-width="4" stroke-linecap="round" />
    """,
    "clock": """
      <circle cx="64" cy="64" r="46" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="64" cy="64" r="38" fill="url(#grad_inner)" />
      <circle cx="64" cy="64" r="5" fill="url(#grad_amber)" />
      <path d="M64 36 V64 L82 74" stroke="url(#grad_amber)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none" filter="url(#glow)" />
      <circle cx="64" cy="24" r="2" fill="#EAF0FF" />
      <circle cx="104" cy="64" r="2" fill="#EAF0FF" />
      <circle cx="64" cy="104" r="2" fill="#EAF0FF" />
      <circle cx="24" cy="64" r="2" fill="#EAF0FF" />
    """,
    "folder": """
      <path d="M22 34 C22 28 26 24 32 24 H50 L60 36 H96 C102 36 106 40 106 46 V88 C106 94 102 98 96 98 H32 C26 98 22 94 22 88 Z" fill="url(#grad_primary)" filter="url(#shadow)" />
      <path d="M22 46 H106 V88 C106 94 102 98 96 98 H32 C26 98 22 94 22 88 Z" fill="url(#grad_highlight)" opacity="0.8" />
      <path d="M36 60 H76" stroke="url(#grad_amber)" stroke-width="6" stroke-linecap="round" />
      <path d="M36 74 H62" stroke="#EAF0FF" stroke-width="5" stroke-linecap="round" opacity="0.7" />
    """,
    "magnifier": """
      <circle cx="54" cy="54" r="32" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="54" cy="54" r="22" fill="url(#grad_inner)" opacity="0.9" />
      <path d="M78 78 L106 106" stroke="url(#grad_amber)" stroke-width="14" stroke-linecap="round" filter="url(#shadow)" />
      <ellipse cx="46" cy="44" rx="10" ry="6" fill="#FFF" opacity="0.4" transform="rotate(-30 46 44)" />
    """,
    "gear": """
      <circle cx="64" cy="64" r="36" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="64" cy="64" r="16" fill="#06080F" />
      <circle cx="64" cy="64" r="10" fill="url(#grad_amber)" />
      <path d="M64 14 V26 M64 102 V114 M14 64 H26 M102 64 H114 M28 28 L38 38 M90 90 L100 100 M28 100 L38 90 M90 38 L100 28" stroke="url(#grad_highlight)" stroke-width="12" stroke-linecap="round" />
    """,
    "compass": """
      <circle cx="64" cy="64" r="46" fill="url(#grad_primary)" filter="url(#shadow)" />
      <circle cx="64" cy="64" r="40" fill="url(#grad_inner)" />
      <circle cx="64" cy="64" r="3" fill="#FFF" />
      <polygon points="64,22 72,60 64,68 56,60" fill="url(#grad_amber)" filter="url(#glow)" />
      <polygon points="64,106 72,68 64,60 56,68" fill="#38BDF8" opacity="0.85" />
      <circle cx="64" cy="64" r="6" fill="#0B1020" stroke="url(#grad_amber)" stroke-width="2" />
    """,
    "constellation": """
      <circle cx="64" cy="64" r="46" fill="url(#grad_inner)" filter="url(#shadow)" />
      <path d="M34 44 L60 30 L90 48 L84 84 L46 80 Z" stroke="url(#grad_highlight)" stroke-width="3" stroke-dasharray="4 2" fill="none" opacity="0.8" />
      <circle cx="34" cy="44" r="6" fill="url(#grad_amber)" filter="url(#glow)" />
      <circle cx="60" cy="30" r="7" fill="#38BDF8" filter="url(#glow)" />
      <circle cx="90" cy="48" r="8" fill="url(#grad_amber)" filter="url(#glow)" />
      <circle cx="84" cy="84" r="6" fill="#EC4899" filter="url(#glow)" />
      <circle cx="46" cy="80" r="5" fill="#38BDF8" filter="url(#glow)" />
    """,
}

TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" fill="none">
  <defs>
    <linearGradient id="grad_primary" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8" />
      <stop offset="50%" stop-color="#4F46E5" />
      <stop offset="100%" stop-color="#1E1B4B" />
    </linearGradient>
    <linearGradient id="grad_highlight" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#818CF8" />
      <stop offset="100%" stop-color="#312E81" />
    </linearGradient>
    <linearGradient id="grad_inner" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0F172A" />
      <stop offset="100%" stop-color="#020617" />
    </linearGradient>
    <linearGradient id="grad_amber" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FDE047" />
      <stop offset="40%" stop-color="#E8B04B" />
      <stop offset="100%" stop-color="#B45309" />
    </linearGradient>
    <filter id="shadow" x="-20%" y="-20%" width="150%" height="150%">
      <feDropShadow dx="0" dy="8" stdDeviation="6" flood-color="#000" flood-opacity="0.6" />
    </filter>
    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
  </defs>
  {content}
</svg>"""

for name, svg_body in ICONS.items():
    svg_str = TEMPLATE.format(content=svg_body.strip())
    path = OUT_DIR / f"{name}.svg"
    path.write_text(svg_str, encoding="utf-8")
    print(f"[OK] Wrote {path.name}")
