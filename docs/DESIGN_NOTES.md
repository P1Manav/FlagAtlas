# FlagAtlas V6 Design Notes: The Cartographer's Atlas

## 1. Design Concept & Identity: "The Atlas"

Traditional developer and security dashboards fall into generic "dark SaaS with flat slate-950 and neon cyan badges" templates. FlagAtlas departs from this aesthetic with an original identity inspired by classical celestial and marine cartography: **a cartographer's living map of feature flags**. 

Flags are not merely rows in a database—they are coordinates in an enterprise runtime space, steering traffic, exposing or isolating sensitive capabilities, and creating unseen attack surfaces. The visual metaphor pairs deep oceanic ink-navy surfaces (`#06080F`, `#0B1020`) with fine graticule/contour textures, glowing brass coordinates (`#E8B04B`), celestial constellation clusters, and refined glass elevations. Every view communicates precision, spatial hierarchy, and navigational clarity.

---

## 2. Study of Reference Sites (Inspiration & Learnings)

As required by the V6 design overhaul, each reference was studied for specific user-experience patterns and visual mechanics:

### 2.1 ThreeUI (`threeui.com/browse`)
ThreeUI demonstrates how WebGL and Three.js scenes should be integrated into product workflows rather than acting as distracting gimmicks. What we took from ThreeUI is the discipline of subtle scene composition: subtle camera pointer parallax, real material properties (emissive lighting, transmission, and roughness), and restrained bloom that makes nodes feel like illuminated celestial objects rather than flat geometric sprites. Crucially, ThreeUI emphasizes graceful degradation: if WebGL is unavailable or the user requests reduced motion, the scene yields cleanly to a high-fidelity 2D vector fallback without breaking application layout.

### 2.2 Scrolltide (`scrolltide.co`)
Scrolltide showcases intentional, scroll-choreographed narratives where each section answers a specific question in a visitor's mental model. From Scrolltide, we adopted the numbered architectural workflow and the live posture strip: anchoring the landing experience with dynamic metrics that update live from real data. We implemented Framer Motion scroll and entrance reveals, ensuring micro-interactions feel tactile while respecting `prefers-reduced-motion` across every viewport.

### 2.3 Supahero (`supahero.io`) & CTA Gallery (`cta.gallery`)
Supahero and CTA Gallery demonstrate that high-converting developer tools require unequivocal visual hierarchy. We adopted their two-tiered call-to-action structure: a single dominant primary action ("Open the Map") paired with a contextual secondary action ("Run a Scenario"), supported immediately by an authentic social proof and operational proof strip. Instead of inflated marketing claims, our proof strip surfaces real system metrics (verified SHA-256 chain blocks, live Flagsmith flags, and AST-scanned routes).

### 2.4 Navbar Gallery (`navbar.gallery`)
Navbar Gallery illustrates how complex platforms with deep feature sets solve navigation overflow without cramping the interface. The overflowing 14-tab horizontal bar is replaced with a floating liquid-glass top bar and structured mega-menu panels. Features are categorized into clear cognitive domains—**Observe**, **Analyze**, **Defend**, **Intelligence**, and **Lab**—each accompanied by an icon, title, and one-sentence description. A persistent operational health cluster keeps critical daemon and ledger states in view without encroaching on the user menu.

### 2.5 Refero Design (`refero.design`)
Refero's curation of real-world production dashboards informed our dense data presentation. Security and infrastructure operators require high information density: sticky table headers, compact status pills, monospaced coordinate badges, and seamless slide-out side drawers that preserve table context. Empty states are given dignified presentation with illuminated 3D iconography rather than blank gray voids.

### 2.6 GetLayers (`getlayers.ai`) & Draftly (`draftly.space/3d-templates`)
GetLayers and Draftly demonstrate the cinematic power of deep dark-mode palettes accented with subtle iridescence and glassmorphism. We incorporated their layered panel depth: multi-stop gradients with hairline borders (`rgba(255, 255, 255, 0.08)`), subtle background grain overlays, and soft radial glows that lift interactive cards above the dark void while maintaining strict WCAG AA contrast compliance.

### 2.7 3DIcons (`3dicons.co`)
3DIcons highlights the value of tangible, illuminated three-dimensional iconography in humanizing technical platforms. We curated and created a self-hosted suite of glossy 3D icons (shield, lock, key, bell, chart, cloud, target, bug, clock, folder, magnifier, gear, and compass) located directly in `frontend/public/3d-icons/`. All assets are bundled locally with zero external network dependencies, ensuring fully offline operation.

---

## 3. Design Tokens

### Surfaces & Gradients
- `surface-ink`: `#06080F` (Base background)
- `surface-panel`: `#0B1020` (Glass card background, 80% opacity with backdrop-blur)
- `surface-raised`: `#111833` (Elevated modals, tooltips, and floating menus)
- `border-hairline`: `rgba(255, 255, 255, 0.08)`
- `border-highlight`: `rgba(255, 255, 255, 0.16)`

### Typography
- **Display**: Fraunces (`@fontsource/fraunces`), warm serif with editorial presence for hero headers and section titles.
- **UI / Body**: Inter Variable (`@fontsource-variable/inter`), clean geometric neo-grotesque for high-density tables and navigation.
- **Code / Coordinates**: JetBrains Mono Variable (`@fontsource-variable/jetbrains-mono`), high-legibility monospace for flag names, hashes, coordinates, and diff previews.

### Accents & Semantic Risk
- **Brass / Cartographic Accent**: `#E8B04B` (Coordinate labels, compass markings, focal elements)
- **Aurora Gradient**: `linear-gradient(135deg, #38BDF8 0%, #818CF8 50%, #C084FC 100%)`
- **Low Risk**: `#22C55E` (Emerald green)
- **Medium Risk**: `#F59E0B` (Amber gold)
- **High Risk**: `#F97316` (Deep orange)
- **Critical Risk**: `#EF4444` (Crimson red)
- **Vulnerable / Misuse**: `#EC4899` (Vivid magenta)

---

## 4. Asset Licences & Third-Party Attribution
- `@fontsource/fraunces`: SIL Open Font License 1.1 (Self-hosted)
- `@fontsource-variable/inter`: SIL Open Font License 1.1 (Self-hosted)
- `@fontsource-variable/jetbrains-mono`: SIL Open Font License 1.1 (Self-hosted)
- 3D Icon Suite (`frontend/public/3d-icons/`): CC0 / Public Domain / Self-generated vector-3D assets (Fully offline, zero runtime CDN)
- Mermaid.js (`v11`): MIT License (Client-side bundled)
- Dagre layout engine: MIT License
- cmdk: MIT License
- Framer Motion: MIT License
