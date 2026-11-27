# FlagAtlas Frontend Cockpit

The web control plane for **FlagAtlas**, built with Vite, React 19, TypeScript, and Tailwind CSS.

## Features

- **Inventory & Flag Dossier**: Real-time feature flag inventory with automated risk scoring and slide-out dossier detailing AST code references (`file:line`), protection scopes, and blast radiuses.
- **Hero Action Drawer**: 4-step guarded workflow (Preview Diff -> Approve exact SHA-256 `diff_hash` -> Apply with live drift check & verify -> Safe Undo).
- **Interactive Flow Routes**: Canvas powered by `@xyflow/react` showing live route health (`active`, `blocked`, `unreachable`, `vulnerable`) and simulated overrides.
- **Attack Surface Graph**: Multi-tier graph mapping flags -> files -> endpoints, detecting UI-hidden yet API-open vulnerabilities.
- **Cryptographic Timeline**: Chronological event scrub bar with one-click **Verify Ledger Chain** validation.
- **Leak Radar**: Secret credential exposure detection across client and server keys with strictly masked values (`sk_test_***`).
- **Policy Board**: Active rule violations showing live auto-revert badges, loop guards, and Action Service remediation.
- **Local AI Copilot**: Ollama-powered assistant with clickable `file:line` source citations and read-only safety guardrails.
- **Constellation Map**: Force-directed graph powered by `react-force-graph-2d` showing flag dependencies and ownerless rings.

## Development

```bash
npm install
npm run dev
```

Runs the development server on `http://127.0.0.1:5173`. Proxies API calls to `http://127.0.0.1:8100`.

## Production Build

```bash
npm run build
npm run preview
```
