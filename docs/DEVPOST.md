# FlagAtlas: Cryptographic Security & Visual Control Plane for Self-Hosted Flagsmith

> **Track 03 Submission: "Toggle Wars" — WeMakeDevs Hackathon (Nov 2026)**
> **Tagline:** Turning self-hosted Flagsmith into a verifiable security, analysis, and visualization control plane with live attack surface discovery, a cryptographic SHA-256 audit ledger, policy auto-revert, code tracing, and a local AI copilot.
> **Repository:** `https://github.com/<owner>/FlagAtlas` *(Owner adds before submitting)*
> **Demo Video:** `https://youtu.be/...` *(Owner adds uploaded video link; rendered MP4s in demo_video/out/)*

---

## Inspiration

Feature flags have revolutionized software engineering, giving teams the agility to deploy dark code, conduct canary rollouts, and toggle features instantly. However, **feature flags are live production deployments operating without compiler checks, type verification, or automated test pipelines.**

In modern self-hosted environments:
1. **A single toggle can compromise an entire system**: Turning off an authentication guard or exposing a test API key bypasses all static security gates.
2. **Audit trails are fragile**: Open-source self-hosted feature flag platforms often lack built-in, tamper-evident audit logs and enterprise change requests.
3. **Engineers lack architectural visibility**: Developers flip flags without understanding their downstream impact on API endpoints, database migrations, or security attack surfaces.
4. **Drift and blind changes cause outages**: When an incident occurs, determining which flag changed, who changed it, and how to safely roll it back takes hours of frantic debugging.

We built **FlagAtlas** to bridge the chasm between feature management and production security. FlagAtlas acts as an intelligent control plane and safety harness for self-hosted Flagsmith, delivering real-time attack surface discovery, cryptographic ledger tracking, guarded execution, and local AI explanation.

---

## What FlagAtlas Does

FlagAtlas connects directly to self-hosted Flagsmith and your codebase to deliver five foundational security pillars:

### 1.  The Guarded Action Service (The Hero Workflow)
In FlagAtlas, neither users nor AI agents can directly write to Flagsmith. Every state mutation must pass through our **Action Service** via a strict 4-step guarded pipeline:
1. **Preview**: Computes a precise JSON diff, performs migration gatekeeper checks against target databases, and generates a canonical SHA-256 `diff_hash`.
2. **Approve**: An authenticated human operator explicitly approves the exact `diff_hash`.
3. **Apply with Drift Check**: Before writing to Flagsmith, the Action Service checks for external state drift. If another operator modified the flag in the interim, the write is aborted (HTTP 409 Conflict). Upon verification of the live state, the change is committed.
4. **Safe Undo**: Every applied action can be reversed with a single click, complete with live state verification and reverse ledger logging.

### 2.  Cryptographic SHA-256 Hash-Chained Ledger
To solve the lack of native audit logging in OSS Flagsmith, FlagAtlas introduces a tamper-evident audit ledger. Every flag creation, toggle, value change, and policy auto-revert is recorded as a block linked to the previous block's SHA-256 digest. An operator can click **Verify Ledger Chain** in the UI to mathematically prove that the audit log has never been altered or truncated.

### 3.  Live Attack Surface & Flow Route Intelligence
Using a custom Python AST code scanner, FlagAtlas analyzes your application repositories without executing untrusted code. It maps flags directly to files, functions, and API routes:
- **Interactive Flow Canvas**: Powered by React Flow, visualizes API routes as `active`, `blocked`, `unreachable`, or `vulnerable`. Operators can simulate flag overrides in real time.
- **Attack Surface Graph**: Detects critical flaws like **UI-Hidden / API-Open** vulnerabilities (where a UI button is conditionally hidden by a flag, but the underlying backend API endpoint remains exposed and unprotected). A live sandbox probe validates these findings in real time.

### 4.  Policy Engine with Live Auto-Revert & Loop Guard
Security policies (defined in human-readable YAML) continuously inspect all feature flags:
- Enforces rules like `forbid_enabled_in_env` (e.g., test billing keys forbidden in production) and `invalid_state` rules (e.g., flag B cannot be enabled if prerequisite flag A is disabled).
- When a forbidden state is detected, FlagAtlas initiates a **live auto-revert** through the Action Service using a designated system actor (`policy:<rule_id>`), verifying the state rollback and persisting the violation history.
- An intelligent **Loop Guard** tracks remediation frequency to prevent flapping if an external script continuously re-enables a bad flag.

### 5.  100% Local AI Copilot (Zero Cloud Calls)
FlagAtlas integrates a local AI assistant powered by Ollama (with BM25 keyword search and template fallbacks):
- **Verified AST Citations**: Answers questions about flag risks, architecture, and remediation with verified `file:line` source badges derived directly from code scanning, omitting citations when no code reference exists.
- **Strictly Read-Only**: The copilot can only inspect and explain; it cannot mutate flags or bypass the Action Service.
- **Privacy Guaranteed**: Operates entirely offline on consumer hardware (~6 GB VRAM) with zero external LLM API dependencies.

### 6.  Experiment Guard (Flagsmith Multivariate Auditing)
Purpose-built for the hackathon's Experimentation theme, Experiment Guard validates multivariate split configurations:
- **Variant Weight Sum Auditing**: Detects allocation misconfigurations where variant percentages fail to sum to 100%.
- **Critical Flag Protection**: Flags mission-critical payment and authentication flags running unauthorized live multivariate splits in production.
- **Sensitive Audience Trait Detection**: Catches demographic and sensitive PII traits (`salary`, `health`, `ssn`) used in audience segment rules.
- **Variant Secret Leaks**: Uncovers unmasked tokens or internal corp endpoints embedded in variant remote config values.

### 7.  Unified Incident Replay & Root Cause Correlator
- **Time-Aligned Replay Scrubber**: Aligns production error volume, ledger flag modifications, and policy violation events on a single chronological Recharts area chart with play/pause playback controls.
- **AST + Temporal Scoring**: Ranks suspect flags using both AST callgraph proximity and a 60-minute temporal window.
- **Guarded Remediation**: Offers one-click "Propose Rollback" dispatching inverse diffs directly into the Action Service.

---

## Honest Disclosure: Working with OSS Flagsmith

We believe in complete engineering honesty. Open-source self-hosted Flagsmith is a fantastic, lightweight engine, but it has natural limits compared to enterprise SaaS offerings. FlagAtlas addresses these limitations head-on without fabricating data:

| Feature | OSS Flagsmith Reality | How FlagAtlas Addresses It |
|---|---|---|
| **Audit Logging** | Not included in the OSS edition. | FlagAtlas maintains an independent, append-only, SHA-256 hash-chained ledger. |
| **RBAC & Approval Workflows** | Single project, no server-enforced change requests. | FlagAtlas enforces the Action Service (Preview -> Approve -> Apply) at the control plane layer. |
| **API Key Usage** | Keys do not expose `last_used` timestamps. | FlagAtlas explicitly displays `null` with a clear `OSS Limitation` badge in the UI rather than inventing timestamps. |
| **Direct Dashboard Edits** | Direct edits on Flagsmith cannot be preemptively blocked. | FlagAtlas detects drift via webhooks and sync, records the event, and triggers policy auto-revert if forbidden. |

---

## How We Built It

FlagAtlas is architected as a modular, high-performance security platform:

![FlagAtlas Architecture](architecture.png)
*(Rendered vector SVG available at [architecture.svg](architecture.svg))*

- **Backend (Python / FastAPI)**:
  - 19 specialized REST routers handling auth, setup health, inventory, action service, timeline, policy, attack surface, flow routes, constellation, experiments, incidents replay, and AI copilot.
  - SQLite with `BEGIN IMMEDIATE` transaction locking to guarantee zero ledger fork conditions.
  - Code scanner combining Python's `ast` module for `.py` files with deterministic regex matchers for JS/TS/HTML/Jinja templates.
  - Constant-time bcrypt password hashing with IP rate limiting and `HttpOnly` `SameSite=Lax` cookies.
- **Frontend (React 19 / TypeScript / Vite / Tailwind CSS)**:
  - **Cartographer Visual Identity**: Deep ink canvas (`#06080F`), dark panel (`#0B1020`), brass/amber coordinates (`#E8B04B`), self-hosted fonts (`Fraunces`, `Inter Variable`, `JetBrains Mono Variable`), and 14 self-hosted 3D icons (`frontend/public/3d-icons/`).
  - **Floating App Shell & Navigation**: Floating glass navbar with 5 mega-menu groups (Observe, Analyze, Defend, Intelligence, Lab) and quick keyboard Command Palette (`cmdk`, Ctrl/Cmd+K).
  - **Route-Level Code Splitting**: Initial JS bundle slashed from **1.27 MB to 126 kB gzip** via dynamic imports.
  - **Cinematic Start Here**: 3D rotating cartographic globe (Three.js), 5 pillars bento grid, live posture strip, setup checklist, and embedded architecture diagram.
  - **Dual Diagram Views**: Flow Routes and Attack Surface provide toggleable Client-Side Mermaid clustered flowcharts (Public/Checkout/Payment/Admin subgraphs) and interactive React Flow canvases with Dagre layered layouts.
  - **Constellation Map in 3 Modes**: 3D WebGL space with emissive glowing star nodes, planetary rings for ownerless flags, text sprite labels, 800-particle starfield + 2D glowing canvas + Mermaid cluster overview.
  - Reusable **Action Drawer** enabling seamless 4-step approvals across all screens.
  - Global error, loading, and empty state patterns with zero external CDN dependencies.
- **Demo Target Application (`demo-shop`) & Scenario Lab**:
  - A realistic e-commerce application built with FastAPI and the official `flagsmith` Python SDK (`flagsmith==6.7.0`), featuring remote/local evaluation, Flagsmith Inspector with `"Show me the code"`, 2s live polling + change toasts, identity/segment switcher, remote config, A/B banners, and a dedicated Scenario Lab (`/lab`) to safely trigger and reset 9 rogue-edit scenarios.
- **Infrastructure & Testing**:
  - One-command native launcher (`scripts/demo_up.ps1` / `scripts/demo_up.sh`) serving Flagsmith Dashboard UI at `:8080` from `.runtime/flagsmith-fe/` without touching read-only `flagsmith/`, plus prepared Docker Compose recipes.
  - Automated test suite verified: **130/130 unit tests passed** (clean unseeded DB reproducible in 49.6s; 103 backend + 27 demo-shop), **256/261 live E2E tests passed** (5 expected multi-tenant master key skips, 0 failures in 10m 39s; last measured on the author's workstation on 2026-11-28), **21/21 Playwright UI & visual check tests passed** (last measured on the author's workstation on 2026-11-28), **15/15 local AI benchmark evals passed** on consumer NVIDIA RTX 3060 Ti GPU (2.6s avg warm latency, 100% genuine AST citations; last measured on the author's workstation on 2026-11-28), and **338 tracked files scanned with zero secrets found**. High-res architecture diagram rendered offline at **2996 x 4344 px** with 4 native Mermaid diagram specs in `docs/diagrams/`.

---

## Accomplishments We're Proud Of

1. **Zero Secret Leaks**: All synthetic API keys and credentials are systematically masked (`sk_test_***`) across all API responses, logs, and frontend interfaces.
2. **100% Free & Open-Source**: Zero paid services, zero external API keys, zero proprietary SDKs.
3. **Live Verification Across Stack**: Backend unit tests, DemoShop tests, Playwright UI checks, and live E2E tiers executed against running Flagsmith, DemoShop, and FlagAtlas services.
4. **Hero Action Service Workflow**: Solved concurrent race conditions and drift conflicts during feature flag updates with canonical hash binding and live state verification.
5. **Real Derived Data**: Replaced synthetic mocks with real code-scanner graphs (Python `ast` + regex JS/Jinja), live Flagsmith Admin API entities, and real SQLite migration gatekeeper checks, with explicit honest fallbacks when live APIs are unreachable.

---

## What We Learned

- **Bridging Dynamic Flags with Static Code**: Code analysis of feature flags requires understanding both static syntax trees and runtime environment evaluations. Building an AST scanner that correctly associates routes, decorators, and conditional blocks was one of the most rewarding parts of the project.
- **Cryptographic Ledgers in Python**: Implementing a tamper-evident audit ledger requires binding every single column — sequence, timestamp, actor, event type, environment, and state payload — into the SHA-256 hash. Any omission allows subtle replay or tampering attacks.
- **Timing and Security in UI Tests**: Using standard 12-round bcrypt hashing in automated test suites can introduce non-deterministic timing delays in fast Playwright runs. Providing an explicit development environment override (`FLAGATLAS_ENV=dev`) with tuned rounds guarantees both production security and instantaneous test suite execution.

---

## What's Next for FlagAtlas

- **Multi-Language AST Parsers**: Extend native AST parsing beyond Python (currently Python `ast` + regex matchers for JS/TS/Jinja) to Go, Rust, Java, and TypeScript via tree-sitter.
- **GitOps Integration**: Allow FlagAtlas policies and flag changes to be exported as pull requests back into infrastructure-as-code repositories.
- **OpenTelemetry Span Correlation**: Correlate flag changes directly with distributed tracing spans to pinpoint latency regressions down to microsecond thresholds.
- **Decentralized Ledger Anchoring**: Periodically anchor the SHA-256 ledger root hash to a public blockchain or RFC 3161 timestamping authority for verifiable external compliance.

---

## Try It Out (Quickstart)

### Option 1: Native Local Scripts (Fastest)

**Windows (PowerShell):**
```powershell
.\scripts\demo_up.ps1
```

**Linux / macOS (Bash):**
```bash
./scripts/demo_up.sh
```

### Option 2: Docker Compose

```bash
docker compose up -d --build
```

*(Note: Docker Compose configuration features multi-stage builds and healthchecks; native scripts above provide the verified local runtime on this developer workstation).*

Access the FlagAtlas dashboard at `http://127.0.0.1:5173` (or port 80 in Docker) using the `FLAGATLAS_ADMIN_USERNAME` and `FLAGATLAS_ADMIN_PASSWORD` configured in your `.env` file, and open Flagsmith Dashboard at `http://127.0.0.1:8080` (`:8000` in Docker). See [docs/DEMO_FLOW.md](DEMO_FLOW.md) for the complete walkthrough.
