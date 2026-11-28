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

---

## 5. Evidence-Based Flag Dossier & Confidence Formula

The Flag Dossier is synthesized strictly from verifiable codebase AST evidence, policy rules, and ledger history. It makes zero ungrounded assertions:

### 5.1 Evidence-Derived Fields
- **What It Protects (`what_it_protects`)**: Derived from AST code references (line numbers, enclosing function, associated HTTP route), route classification from `policies/scanner.yaml` (admin, payment, auth), dependency topology, and non-generic description. Scanned targets are derived dynamically from configured scan roots (e.g. `FLAGATLAS_SCAN_ROOTS`), never hardcoded. Flags with zero code references state "No code references found" and make no protection claims.
- **Protections (`protections`)**: Derived strictly from existing controls: matching policy rule IDs, diff-bound Action Service approval requirements, server-key isolation, assigned owners, and governance tags. Open-source Flagsmith does not bundle proprietary RBAC; hence RBAC is never claimed. If no controls cover the flag, the dossier reports "No FlagAtlas controls currently cover this flag".
- **Effect When Off (`effect_when_off`)**: Identifies guarded HTTP endpoints and UI components that change when the flag is disabled, downstream dependent flags (`depended_on_by`) that will fail or operate in degraded mode, and policy constraints that would be invalidated.
- **Effect When Missing or Deleted (`effect_when_missing_or_deleted`)**: Reports the fallback default value passed in the SDK call if statically visible in AST analysis (e.g. 3rd positional or `default=` parameter in `get_feature_value`). When not visible, reports "default not statically visible".
- **AI Explanation (`ai_explanation`)**: Optional informational summary generated strictly by the local model. The AI explanation never overrides rule-derived or AST-derived fields.

### 5.2 Confidence Score Formula
Confidence is computed deterministically as the sum of 5 verifiable evidence signals (bounded between 0.0 and 1.0):

$$\text{Confidence} = \min\left(1.0, S_{\text{refs}} + S_{\text{endpoints}} + S_{\text{deps}} + S_{\text{owners}} + S_{\text{desc}}\right)$$

1. **AST Code References ($S_{\text{refs}}$, max 0.30)**:
   - $0.30$ if one or more AST references are verified in codebase scan.
   - $0.00$ if zero code references found.
2. **Endpoint Mapping ($S_{\text{endpoints}}$, max 0.20)**:
   - $0.20$ if an associated HTTP route endpoint is verified.
   - $0.10$ if an enclosing function is verified without an HTTP route.
   - $0.00$ if neither route nor function is mapped.
3. **Dependency Topology ($S_{\text{deps}}$, max 0.15)**:
   - $0.15$ if the flag has upstream dependencies or downstream dependents.
   - $0.00$ if unlinked to any flag dependencies.
4. **Ownership Attribution ($S_{\text{owners}}$, max 0.15)**:
   - $0.15$ if team or developer ownership is assigned in metadata.
   - $0.00$ if ownerless.
5. **Detailed Description ($S_{\text{desc}}$, max 0.20)**:
   - $0.20$ if a custom, informative description (> 10 characters) is provided.
   - $0.05$ if a minimal or generic stub description is present.
   - $0.00$ if description is missing.
