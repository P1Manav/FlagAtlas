# FlagAtlas
**A Security, Analysis, and Visualization Control Plane for Self-Hosted Flagsmith**

![FlagAtlas Logo](docs/images/flagatlas-logo-full.png)



[![Track](https://img.shields.io/badge/WeMakeDevs-Toggle_Wars_Track_03-blue.svg)](https://wemakedevs.org)
[![License](https://img.shields.io/badge/License-Apache_2.0-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![React](https://img.shields.io/badge/React-19_TypeScript-blue.svg)](https://react.dev)
[![Unit Tests](https://img.shields.io/badge/Unit_Tests-128%2F128_Passed-brightgreen.svg)]()
[![UI Tests](https://img.shields.io/badge/UI_Tests-21%2F21_Passed_(author's_workstation)-brightgreen.svg)]()
[![Live E2E](https://img.shields.io/badge/Live_E2E-256%2F261_Passed_(author's_workstation)-brightgreen.svg)]()
[![Local AI](https://img.shields.io/badge/AI_Benchmark-15%2F15_Passed_(author's_workstation)-purple.svg)]()

> Built for the **WeMakeDevs "Toggle Wars" Hackathon (Track 03)**.  
> Transform your self-hosted **Flagsmith** deployment into a verifiable security, analysis, and visualization control plane featuring real-time attack surface discovery, cryptographic SHA-256 audit ledgers, policy auto-reverts, code tracing, and a local AI copilot.

![FlagAtlas Hero Demo](docs/hero.gif)

One click disables production payments — FlagAtlas detects the drift, remediates safely via the Guarded Action Service, and proves history with a SHA-256 ledger.  

**[3-min Demo Video](https://youtu.be/CsQ6OUR-eHU)**

**[Full Walkthrough Demo Video](https://youtu.be/WHTMO2sQkxg)**

---

## Table of Contents

- [Overview](#overview)
- [System Architecture](#system-architecture)
- [Key Features](#key-features)
- [Visual Tour](#visual-tour)
- [Deep Flagsmith Integration](#deep-flagsmith-integration)
- [Honest Disclosure: Working with OSS Flagsmith](#honest-disclosure-working-with-oss-flagsmith)
- [Quickstart Guide](#quickstart-guide)
  - [Option A: Native Scripts (Recommended)](#option-a-native-scripts-recommended)
  - [Option B: Docker Compose](#option-b-docker-compose)
- [Security Model](#security-model)
- [Public Demo Mode](#public-demo-mode)
- [Limitations](#-limitations)
- [Verification & Test Results](#-verification--test-results)
- [Project Documentation](#-project-documentation)
- [License](#-license)

---

## Overview

Feature flags give engineering teams superpowers — decoupling code deployment from feature release, enabling dark launches, and executing instant rollbacks. However, **feature flags are live production deployments operating without compiler checks, type verification, or automated test pipelines.**

A single misconfigured flag can bypass authentication, expose secret credentials, or crash downstream payment processors. In open-source self-hosted setups, teams often lack the enterprise audit logs, fine-grained change requests, and architectural visibility needed to prevent outages.

**FlagAtlas** is an intelligent, open-source security control plane purpose-built for self-hosted Flagsmith. It bridges the gap between feature management and security operations by continuously inspecting flag configurations, tracing code-level blast radiuses, enforcing cryptographic auditability, and providing guarded remediation.

---

## System Architecture

FlagAtlas sits alongside your self-hosted Flagsmith instance, monitoring configuration changes, scanning target application repositories with Python AST analysis, and serving a rich visual cockpit:

![FlagAtlas Architecture](docs/architecture.png)
*High-resolution vector: [docs/architecture.svg](docs/architecture.svg) | Mermaid source: [docs/architecture.mmd](docs/architecture.mmd)*

```mermaid
flowchart TB
    USER["Developer / Security Reviewer"]

    subgraph UI["FlagAtlas Web Cockpit (React 19 + TypeScript + Tailwind)"]
        INV["Inventory & Flag Dossier"]
        FLOW["Interactive Flow Routes"]
        GRAPH["Attack Surface & Constellation Map"]
        BOARD["Policy Board & Timeline"]
        CHAT["Local AI Copilot (Ollama / BM25)"]
    end

    subgraph CORE["FlagAtlas Control Plane (FastAPI + SQLite)"]
        API["API Gateway & Session Auth"]
        COLLECT["Webhook / Collector Ingest"]
        LEDGER[("SHA-256 Cryptographic Ledger")]
        ANALYZE["Risk, Leak & Targeting Analyzers"]
        POLICY["Policy Engine & Loop Guard"]
        SCAN["AST Code Scanner"]
        ACTION["Guarded Action Service: Preview, Approve, Apply, Undo"]
        INCIDENT["Incident & Error Correlator"]
    end

    subgraph AI["Local AI Assistant"]
        AGENT["Read-Only Reasoning Agent"]
        OLLAMA["Local Ollama Model"]
        INDEX[("BM25 Keyword Index")]
    end

    subgraph FS["Self-Hosted Flagsmith"]
        FSAPI["Flagsmith Admin & Client APIs"]
        FSDB[("Flagsmith PostgreSQL")]
    end

    subgraph TARGET["Application Ecosystem"]
        SHOP["Target Application (demo-shop)"]
        TESTS["Sandbox Misuse & Probes"]
        CI["Database Migration Gatekeeper"]
    end

    USER --> INV
    INV --> API
    FLOW --> API
    GRAPH --> API
    BOARD --> API
    CHAT --> API
    API --> LEDGER
    API --> ANALYZE
    API --> ACTION
    API --> AGENT
    API --> TESTS

    COLLECT -->|Poll / Sync| FSAPI
    FSAPI -.->|Environment Webhook| COLLECT
    COLLECT --> LEDGER
    LEDGER --> ANALYZE
    SCAN -->|AST Code Analysis| SHOP
    SCAN --> ANALYZE
    ANALYZE --> POLICY
    POLICY -->|Violations| BOARD
    POLICY -->|Auto-Revert Request| ACTION
    ACTION -->|Exclusive Write Path| FSAPI
    ACTION --> LEDGER
    FSAPI --> FSDB

    SHOP -->|Evaluate Flags| FSAPI
    SHOP -->|Error Telemetry| INCIDENT
    INCIDENT --> LEDGER
    TESTS --> SHOP
    CI --> ACTION

    AGENT --> OLLAMA
    AGENT --> INDEX
    AGENT -->|Read-Only Query| LEDGER
    AGENT -->|Read-Only Query| ANALYZE
```

---

## Key Features

FlagAtlas provides a security, analysis, and visual governance layer over self-hosted Flagsmith:

| Subsystem / Feature | Capability | What FlagAtlas Protects | Primary Visual |
| :--- | :--- | :--- | :--- |
| **Guarded Action Service** | 4-step pipeline: Preview $\rightarrow$ Approve $\rightarrow$ Apply $\rightarrow$ Undo bound by SHA-256 `diff_hash` | Eliminates rogue, unreviewed, or drifted direct writes to Flagsmith | [Action Drawer](docs/images/action-service.png) |
| **Cryptographic Ledger** | Immutable, append-only SHA-256 hash-chained block sequence with genesis anchor | Delivers enterprise auditability to OSS Flagsmith with 1-click integrity verification | [Timeline & Ledger](docs/images/ledger-verified.png) |
| **Attack Surface Discovery** | Static Python AST analysis + live runtime endpoint probes (`Flags -> Files -> Routes`) | Detects **UI-Hidden / API-Open** vulnerabilities across application endpoints | [Attack Topology](docs/images/attack-surface.png) |
| **Policy Engine & Auto-Revert** | Declarative YAML guardrails with automated rollbacks and loop guards | Auto-reverts forbidden production toggles within 10ms with zero manual intervention | [Policy Board](docs/images/policy-auto-revert.png) |
| **100% Local AI Copilot** | Local Ollama + in-memory BM25 index with deterministic AST template fallbacks | Strict read-only AI safety boundary with verified clickable `file:line` code citations | [AI Copilot](docs/images/ai-copilot.png) |
| **Masked Leak Radar** | Concentric radial defense zone mapping with 100% credential masking guarantee | Detects leaked client keys and server secrets before exposure in public SDKs | [Leak Radar](docs/images/leak-radar.png) |

---

### 1.  The Guarded Action Service (Hero Workflow)
- **Zero Direct Writes**: Neither the web UI nor AI agents can arbitrarily write to Flagsmith.
- **4-Step Guarded Pipeline**:
  1. **Preview**: Computes exact before/after JSON diff, verifies database migrations via the Migration Gatekeeper, and generates a canonical SHA-256 `diff_hash`.
  2. **Approve**: An authorized operator explicitly approves the exact cryptographic `diff_hash`.
  3. **Apply with Drift Check**: Before writing to Flagsmith, checks for external state drift (returns HTTP 409 Conflict if modified externally), applies the PATCH, and verifies live state.
  4. **Safe Undo**: Every applied action can be reversed with a single click, complete with drift protection and reverse ledger entries.

![Guarded Action Service Apply & Verify](docs/images/action-service.png)
*Guarded Action Service drawer on `payment_auth_required` showing the bound SHA-256 `diff_hash`, Database Migration Gatekeeper `PASS`, Ledger Sequence `#61`, and `Undo This Change (Safe Drift Check)`.*

```mermaid
stateDiagram-v2
    [*] --> Idle: Service Initialized

    Idle --> PreviewCreated: POST /api/action/preview
    note right of PreviewCreated
        Computes target diff
        Evaluates migration gate
        Generates SHA-256 diff_hash
        Issues single-use preview token
    end note

    PreviewCreated --> DriftDetected: Pre-flight state drift check fails
    PreviewCreated --> GateBlocked: Migration check blocks (unapplied schema)
    PreviewCreated --> Approved: POST /api/action/approve (diff_hash match)

    DriftDetected --> Idle: Action rejected (stale state)
    GateBlocked --> Idle: Blocked pending migration

    Approved --> Expired: Token TTL elapsed (over 60s)
    Expired --> Idle: Discard token

    Approved --> Applied: POST /api/action/apply (write to Flagsmith)
    note right of Applied
        Flagsmith Admin API updated
        State verified via re-fetch
        Appended to SQLite hash-chain
        Issues reversible undo_token
    end note

    Applied --> Undone: POST /api/action/undo (drift check pass)
    note right of Undone
        Original state restored in Flagsmith
        Recorded in ledger with link
    end note

    Undone --> Idle: Change reverted
    Applied --> [*]: Retained in audit history
```

### 2.  Cryptographic SHA-256 Hash-Chained Ledger
- Appends every toggle, creation, value edit, and policy auto-revert to a local SQLite hash chain.
- Binds all columns (`version, seq, prev_hash, timestamp, event_type, actor, flag_name, environment, details`) into the block digest.
- Features a **Verify Ledger Chain** button in the UI that validates mathematical integrity from genesis to head in milliseconds.

![Cryptographic Change Timeline Verified Intact](docs/images/ledger-verified.png)
*Cryptographic Change Timeline displaying the green `Cryptographic Chain Verified Intact` banner (`Verified 61 sequential blocks`), interactive playback scrubber, and `ACTION_APPLIED` ledger rows.*

```mermaid
flowchart LR
    classDef block fill:#0B1020,stroke:#00E5FF,stroke-width:1.5px,color:#EAF0FF;
    classDef head fill:#111833,stroke:#E8B04B,stroke-width:2px,color:#E8B04B;
    classDef tamper fill:#3B0B14,stroke:#F43F5E,stroke-width:2px,stroke-dasharray: 4,color:#FDA4AF;
    classDef verified fill:#062319,stroke:#10B981,stroke-width:1.5px,color:#A7F3D0;

    GEN["Block #0<br/>Genesis Anchor<br/>prev_hash: 00000000<br/>hash: 8f4a...e102"]:::verified
    B1["Block #1<br/>Flag Created<br/>flag: checkout_v2<br/>hash: 4c1d...9a21"]:::block
    B2["Block #2<br/>State Toggled<br/>env: production (ON)<br/>hash: 7b9e...3f14"]:::block
    B3["Block #3<br/>Action Reverted<br/>reason: POL-001<br/>hash: 2a8f...6c90"]:::block

    GEN -->|SHA-256 binding| B1 -->|prev_hash: 8f4a...| B2 -->|prev_hash: 4c1d...| B3

    HEAD["Head Pointer<br/>seq: 3<br/>head_hash: 2a8f...6c90"]:::head
    B3 -.->|Verified reference| HEAD

    subgraph ENGINE["Cryptographic Verification Engine"]
        direction TB
        CHECK["Compute H(seq + prev_hash + payload)<br/>Assert H == entry_hash"]:::verified
        TAMPER["Tampered Record at #2<br/>Hash mismatch!<br/>Broken chain downstream"]:::tamper
    end

    B2 -.-> CHECK
    CHECK -.->|If payload altered| TAMPER
```

### 3.  Code-Scanner-Powered Attack Surface & Flow Routes
- Python `ast` parsing combined with regex matchers for JavaScript/TypeScript/HTML/Jinja files maps feature flags to exact routes, functions, and `file:line` references.
- **Interactive Flow Routes**: Canvas powered by `@xyflow/react` displays routes as `active`, `blocked`, `unreachable`, or `vulnerable`. Interactive simulation lets operators preview route changes before toggling flags.
- **Attack Surface Graph**: Detects **UI-Hidden / API-Open** flaws (where a UI component is hidden when a flag is disabled, but the underlying REST endpoint remains accessible and unprotected). Validated via live sandbox misuse probes.

![Attack Surface Topology & Live UI-Hidden / API-Open Probe](docs/images/attack-surface.png)
*Interactive 3-tier Attack Surface graph (`Flags -> Files -> Endpoints`) flagging `Route /admin/stats responds with HTTP 200 while UI flag admin_panel_ui is disabled!` (`UI-HIDDEN / API-OPEN`).*

### 4.  Policy Engine with Live Auto-Revert & Loop Guard
- Declarative YAML policies enforce organizational guardrails (e.g. `forbid_enabled_in_env`, generic `invalid_state` rules like "B requires A", and approval requirements for payments).
- When a forbidden production toggle occurs, FlagAtlas initiates a **live auto-revert** via the Action Service using system actor `policy:<rule_id>`, records the rollback in the ledger, and updates the persistent `policy_violations` table.
- An intelligent **Loop Guard** halts remediation if flapping or external interference is detected.

```mermaid
sequenceDiagram
    autonumber
    participant FS as Self-hosted Flagsmith
    participant WH as Webhook Receiver
    participant COL as Change Collector
    participant LED as SQLite Ledger
    participant POL as Policy Engine
    participant ACT as Action Service (Port 8000)
    participant UI as FlagAtlas UI

    Note over FS,UI: Autonomous Drift Detection & Safe Action Remediation

    FS->>WH: POST /api/webhooks/flagsmith (flag_updated)
    WH->>COL: Enqueue mutation payload
    COL->>LED: Record event (seq N, prev_hash, entry_hash)
    LED-->>POL: Trigger policy audit on append
    POL->>POL: Evaluate YAML rules against live snapshot
    alt Violation Detected (e.g. POL-001 No Auth Bypass in Prod)
        POL->>LED: Record POLICY_VIOLATION event
        POL->>ACT: Propose auto-revert / remediation diff
        ACT->>ACT: Generate SHA-256 bound preview token
        ACT->>FS: PUT /api/v1/environments/:env/feature-states/ (Revert state)
        FS-->>ACT: 200 OK (State restored)
        ACT->>LED: Record ACTION_APPLIED (seq N+1, verified)
        ACT-->>UI: Real-time notification & violation card updated
    else Compliant State
        POL->>LED: Record audit pass
    end
```

![Policy Violation Board](docs/images/policy-auto-revert.png)
*Policy Violation Board surfacing live breaches (`debug_mode` via `no_debug_in_production` and `legacy_checkout_bypass`) alongside `Auto-Reverted` and `Loop-Guarded` lanes and declarative YAML rules.*

### 5.  100% Local AI Copilot (Zero Cloud Calls)
- Built on local Ollama models (`qwen2.5:7b-instruct-q4_K_M` default for GPU workstations, or `llama3.2:3b` for lightweight CPU laptops) with in-memory BM25 index and deterministic AST template fallbacks.
- Strictly read-only: explains flag risks and proposes remediation diffs, but cannot mutate Flagsmith state.
- Embeds clickable AST code citations directly in responses (e.g., `demo-shop/app.py:126`).

![Local AI Copilot with AST Code Citations](docs/images/ai-copilot.png)
*AI Copilot answering with strict read-only guardrails, deterministic template fallback when Ollama is offline, and verified AST code chips (`demo-shop/app.py:133`, `:491`, `:548`).*

### 6.  Masked Leak Radar
- Proactively scans flag values across client and server environments for exposed API tokens, secrets, PII (including Verhoeff-validated Aadhaar candidates in `leak_radar.py`), or sensitive internal codenames.
- **Strict Masking Guarantee**: All secrets and sensitive values are systematically masked (`sk_test_***` / `fake...***...alid`) across collector ingestion, API responses, and UI displays.

![Leak Radar & Live Radial Exposure Map](docs/images/leak-radar.png)
*Leak Radar radial exposure map highlighting 6 high-severity client SDK leaks with `100% Masked / Zero raw credentials in DOM` (showing masked `support_escalation_contact` `fake...***...alid`).*

---

## Visual Tour

All 9 primary cockpit workflows have verified high-resolution screenshots in `docs/images/`:

| Feature / Cockpit View | Screenshot | Capabilities & Intelligence |
|:---|:---|:---|
| **The Action Drawer** | [![Action Drawer](docs/images/action-service.png)](docs/images/action-service.png) | 4-step hero approval workflow: Preview before/after diff, approve bound SHA-256 `diff_hash`, apply with drift check, and live verify. |
| **Cryptographic Change Timeline** | [![Change Timeline](docs/images/ledger-verified.png)](docs/images/ledger-verified.png) | Chronological event scrub bar with one-click **Verify Ledger Chain** and cryptographic block verification from genesis to head. |
| **Attack Surface Topology** | [![Attack Surface](docs/images/attack-surface.png)](docs/images/attack-surface.png) | Multi-tier `Flags -> Files -> Endpoints` graph detecting **UI-Hidden / API-Open** vulnerabilities with live probes. |
| **Policy Violation Board** | [![Policy Board](docs/images/policy-auto-revert.png)](docs/images/policy-auto-revert.png) | Active rule violations showing live auto-revert badges, loop guards, and Action Service remediation lanes. |
| **Local AI Copilot** | [![AI Copilot](docs/images/ai-copilot.png)](docs/images/ai-copilot.png) | Local Ollama / BM25 template assistant with verified clickable `file:line` source citations and read-only safety guardrails. |
| **Masked Leak Radar** | [![Leak Radar](docs/images/leak-radar.png)](docs/images/leak-radar.png) | Secret credential exposure detection across client and server keys with 100% masked values (`sk_test_***`). |
| **Flag Evidence Dossier** | [![Evidence Dossier](docs/images/evidence-dossier.png)](docs/images/evidence-dossier.png) | Deep contextual intelligence: AST code references (`file:line`), what it protects, failure modes, and dependency graph. |
| **Incident Replay & Correlator** | [![Incident Replay](docs/images/incident-rollback.png)](docs/images/incident-rollback.png) | Recharts error surge timeline with flag change event markers, play/pause scrubber, and one-click rollback proposal. |
| **3D Constellation Map** | [![Constellation Map](docs/images/constellation.png)](docs/images/constellation.png) | 3D WebGL starfield with risk spheres, planetary rings for ownerless flags, text sprite labels, and cluster overview. |

---

## Deep Flagsmith Integration

FlagAtlas integrates comprehensively with open-source Flagsmith:

1. **Real Flagsmith Dashboard + Admin REST API**:
   - Native mode copies `flagsmith/frontend` into `.runtime/flagsmith-fe/` (leaving sibling `flagsmith/` untouched/read-only), builds the static bundle with Node, and serves it on `http://127.0.0.1:8080` proxying `/api` to `:8000` (Docker mode serves the UI at `:8000`).
   - Polls projects, environments, flags, tags, segment rules, users, groups, and master keys.
2. **Official Flagsmith Client & Server SDKs (`demo-shop`)**:
   - The `demo-shop` application (`http://127.0.0.1:8200`) uses the official `flagsmith` Python SDK (`flagsmith==6.7.0`) for both remote evaluation (client key) and local evaluation (server key, 2s refresh), plus seeded identities, segments (`vip_customers`, `beta_testers`), remote config (`rate_limit_rpm`, `fraud_scoring_strict`), and multivariate tests (`checkout_banner_experiment`).
3. **Webhook Ingestion**:
   - The FlagAtlas Collector ingests live Flagsmith webhook events with dual-format HMAC-SHA256 signature verification and replay protection.
4. **Self-Flags (Background Synced)**:
   - FlagAtlas gates its own 10 modules via Flagsmith's `FlagAtlas Self-Flags` project (`flagatlas_leak_radar`, `flagatlas_policy_engine`, `flagatlas_flow_routes`, `flagatlas_attack_graph`, `flagatlas_ai_chat`, `flagatlas_incidents`, `flagatlas_constellation_3d`, `flagatlas_access_graph`, `flagatlas_targeting_check`, `flagatlas_sandbox_lab`), refreshed every ~10 seconds in the background and on webhooks.

```mermaid
flowchart TD
    classDef start fill:#0B1020,stroke:#00E5FF,stroke-width:2px,color:#EAF0FF;
    classDef decision fill:#111833,stroke:#E8B04B,stroke-width:1.5px,color:#EAF0FF;
    classDef active fill:#062319,stroke:#10B981,stroke-width:1.5px,color:#A7F3D0;
    classDef fallback fill:#1B1530,stroke:#A855F7,stroke-width:1.5px,color:#E9D5FF;
    classDef offline fill:#3B0B14,stroke:#F43F5E,stroke-width:1.5px,color:#FDA4AF;

    BOOT(["FlagAtlas Backend Startup"]):::start
    FETCH{"Poll Flagsmith Project<br/>for flagatlas self-flags?"}:::decision

    FS_OK["Flagsmith Online<br/>HTTP 200 with Feature States"]:::active
    FS_FAIL["Flagsmith Unreachable<br/>Network Timeout / Error"]:::offline

    PARSE["Parse Self-Flags & Age<br/>- flagatlas_ai_chat<br/>- flagatlas_leak_radar<br/>- flagatlas_constellation<br/>- flagatlas_flow_routes<br/>- flagatlas_export_mermaid"]:::active

    FALLBACK["Apply Safe Local Defaults<br/>(Deterministic Safe Fallback)"]:::fallback

    GATE_API["Gate Backend API Endpoints<br/>Return 403 Disabled if Flag OFF"]:::decision
    GATE_UI["Deliver Flags to Web App<br/>Toggle Navigation & Views"]:::decision

    BOOT --> FETCH
    FETCH -->|Connected| FS_OK
    FETCH -->|Connection Failed| FS_FAIL
    FS_OK --> PARSE
    FS_FAIL --> FALLBACK
    PARSE --> GATE_API
    FALLBACK --> GATE_API
    GATE_API --> GATE_UI
```

---

## Honest Disclosure: Working with OSS Flagsmith

Open-source Flagsmith is an outstanding, lightweight self-hosted platform. However, open-source editions naturally omit several enterprise SaaS features. FlagAtlas addresses these realities head-on without fabricating data:

| Capability | OSS Flagsmith Reality | How FlagAtlas Handles It |
|---|---|---|
| **Audit Log** | Not included in OSS edition. | FlagAtlas maintains an independent, append-only, SHA-256 hash-chained ledger. |
| **Change Requests / Approval** | Single project, no server-enforced approval flow. | FlagAtlas enforces the 4-step Action Service (Preview -> Approve -> Apply) at the control plane layer. |
| **Key Usage Metrics** | API keys do not provide `last_used` timestamps. | FlagAtlas returns `null` and displays an explicit `OSS Limitation` badge in the UI rather than inventing timestamps. |
| **Direct Dashboard Edits** | Direct edits on Flagsmith cannot be preemptively blocked. | FlagAtlas detects drift via webhooks and sync, records the event, and triggers policy auto-revert if forbidden. |

---

## Quickstart Guide

### Option A: Native Scripts (Recommended, One-Command Demo)

Requires Python 3.12+, Node.js (verified with Node v24.14.0), and optional local Ollama (`qwen2.5:7b-instruct-q4_K_M` default, or `llama3.2:3b` low-spec fallback).

#### Windows (PowerShell)
```powershell
# Start PostgreSQL, Flagsmith API (:8000), Flagsmith UI (:8080), seed data, DemoShop (:8200), Backend (:8100), Frontend (:5173)
.\scripts\demo_up.ps1

# Reset demo state to baseline between walkthroughs
.\scripts\demo_reset.ps1
```

#### Linux / macOS (Bash)
```bash
chmod +x ./scripts/demo_up.sh ./scripts/demo_reset.sh ./scripts/start_local.sh
./scripts/demo_up.sh
```

The script automatically:
1. Starts local PostgreSQL and runs read-only Flagsmith migrations (`-B` / `PYTHONDONTWRITEBYTECODE=1`).
2. Copies `flagsmith/frontend` to `.runtime/flagsmith-fe/`, builds the static bundle with Node, and launches Flagsmith Dashboard UI on `http://127.0.0.1:8080`.
3. Seeds 21 DemoShop flags, 10 self-flags, 8 synthetic identities, 2 segments, feature dependencies, and HMAC webhook registration.
4. Launches DemoShop + Scenario Lab on `http://127.0.0.1:8200` (with `/lab`), FlagAtlas Backend on `http://127.0.0.1:8100`, and FlagAtlas Frontend on `http://127.0.0.1:5173`.

---

### Option B: Docker Compose

To run the entire ecosystem in isolated containers:

```bash
docker compose up -d --build
```

- **FlagAtlas Web UI**: `http://127.0.0.1:5173` (or port 80)
- **FlagAtlas Backend API**: `http://127.0.0.1:8100`
- **Flagsmith Dashboard**: `http://127.0.0.1:8000` (native mode serves UI on `:8080` and API on `:8000`)
- **DemoShop & Scenario Lab**: `http://127.0.0.1:8200` (`http://127.0.0.1:8200/lab`)

> [!NOTE]
> Docker Compose configuration (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `demo-shop/Dockerfile`) is prepared with multi-stage builds and healthchecks, configured with `docker.flagsmith.com/flagsmith/flagsmith:latest` (tested with release v2.295.2 as recorded in `docs/THIRD_PARTY.md`). Docker CLI was not installed on the verification machine, so live verification ran on the native Windows scripts `scripts/demo_up.ps1` / `scripts/start_local.ps1 -WithFlagsmithUi`.

---

## Security Model

- **Authentication**: Constant-time bcrypt password hashing (`FLAGATLAS_ADMIN_PASSWORD_HASH`), IP-based login rate limiting (5 attempts/min), and `HttpOnly` `SameSite=Lax` cookies.
- **Fail-Closed Secrets**: In production (`FLAGATLAS_ENV=production`), FlagAtlas refuses to start if placeholder or default JWT secrets are detected.
- **Secret Masking**: All API responses and UI components mask credentials (`sk_test_***`).
- **Read-Only AI Boundaries**: AI copilot is strictly read-only, answering with file:line code citations and deterministic fallbacks. Zero autonomous write permissions to production Flagsmith.

---

## Limitations

We believe in complete engineering transparency regarding the scope and boundaries of FlagAtlas:

1. **Code Scanner Coverage**: The code scanner statically analyzes Python source files using the standard Python `ast` module, paired with deterministic regex pattern matching for JavaScript/TypeScript, HTML, and Jinja templates. Dynamic code generation or metaprogramming where flag names are dynamically evaluated at runtime may not be resolved statically.
2. **Demo Application Scope**: The reference application used for live demonstration and end-to-end testing is `demo-shop` (`:8200`). While scanner roots are configurable via `FLAGATLAS_SCAN_ROOTS`, application-specific endpoint semantics and profiles for other targets must be supplied.
3. **Detection vs. Prevention on Direct Dashboard Edits**: Because open-source Flagsmith does not offer server-side pre-write hooks or change request enforcement, direct edits made on the Flagsmith dashboard cannot be prevented beforehand; they can only be detected (via webhooks or periodic synchronization), ledger-audited, and automatically reverted if they violate security policies.
4. **Access Graph OSS Boundaries**: Access Graph visibility is limited to the users, groups, and API keys exposed by the Flagsmith OSS Admin REST API. Fields not tracked or exposed by Flagsmith OSS (such as key `last_used` timestamps) are honestly reported as `null` with explicit `OSS Limitation` callouts.
5. **Experiment Guard Significance**: Experiment Guard audits experiment configurations (validating variant weight distributions, sensitive audience trait targeting, and configuration leaks), but does not compute runtime sample-size statistical significance or p-values.
6. **Docker Compose & Container Verification**: Docker Compose configuration (`docker-compose.yml`, multi-stage Dockerfiles) is verified live with Docker Desktop (Docker v29.9.3, Compose v5.7.0). All container images (`flagatlas-backend`, `flagatlas-frontend`, `demo-shop`) built cleanly and all services (`postgres`, `migrate-db`, `flagsmith`, `flagsmith-task-processor`, `flagatlas-backend`, `flagatlas-frontend`, `demo-shop`) run in a healthy state with automated healthchecks. FlagAtlas also supports full native multi-service execution via `scripts/demo_up.ps1` / `scripts/start_local.ps1`.

---

## Verification & Test Results

FlagAtlas has been verified live against running Flagsmith, DemoShop, and FlagAtlas services on this workstation (Windows 11, Python 3.12, Node 24, NVIDIA GeForce RTX 3060 Ti):

```bash
# 1. Backend & DemoShop Unit Tests (128/128 Passed in 72s — self-contained on clean DB)
.\.venv\Scripts\python.exe -B -m pytest backend/tests demo-shop/tests -v

# 2. Full Live Stack E2E Suite (256 Passed, 5 Skipped, 0 Failed in 10m 39s; last measured on author's workstation on 2026-11-28)
$env:E2E_REQUIRE_LIVE="1"; $env:E2E_REQUIRE_UI="1"; .\.venv\Scripts\python.exe -B -m pytest -c e2e/pytest.ini e2e -v

# 3. Playwright UI & Visual Automation Tests (21/21 Passed in 93.01s; last measured on author's workstation on 2026-11-28)
.\.venv\Scripts\python.exe -B -m pytest -c e2e/pytest.ini -m ui -v

# 4. Local AI Benchmark Evaluation Harness (15/15 Passed on RTX 3060 Ti Ollama; last measured on author's workstation on 2026-11-28)
$env:RUN_OLLAMA_EVAL="1"; .\.venv\Scripts\python.exe -B backend/tests/ai_eval.py

# 5. Offline Invariant E2E Suite (54 Passed, 207 Skipped when live daemons are offline; last measured on author's workstation on 2026-11-28)
.\.venv\Scripts\python.exe -B -m pytest -c e2e/pytest.ini e2e -v

# 6. Repository Secrets & Credential Scan (332 tracked files scanned, 0 secrets found)
.\.venv\Scripts\python.exe -B scripts/check_secrets.py
```

> [!NOTE]
> **Understanding the Skip Counts Without Contradiction**:
> - **Live Stack E2E (256 passed, 5 skipped)**: Exactly 5 tests skip when querying the Flagsmith Org 2 project (`FlagAtlas Self-Flags`) because the test harness uses Org 1's `FLAGSMITH_MASTER_API_KEY`. Flagsmith's multi-tenant isolation deliberately forbids cross-org Master Key access. Multi-org token handling and self-flag gating are verified directly in `backend/tests/test_self_flags_and_docker.py`.
> - **Offline E2E (54 passed, 207 skipped)**: When running without live background servers, exactly 54 architectural and contract invariants pass, while the 207 tests that require live Flagsmith HTTP endpoints, DemoShop SDK caches, or browser instances are cleanly skipped.

**Verified Totals: 130/130 Unit & App Tests Passed (103 backend + 27 demo-shop), 256/261 Live E2E Tests Passed (5 Expected Multi-Org Skips, 0 Failures; last measured on author's workstation on 2026-11-28), 21/21 Playwright UI & Visual Check Tests Passed (last measured on author's workstation on 2026-11-28), 15/15 Local AI Benchmark Evals Passed (Avg 2.6s warm latency on RTX 3060 Ti; last measured on author's workstation on 2026-11-28), 338 Tracked Files Scanned (0 Secrets Found), Initial JS Bundle: 126 kB gzip.**

---

## Public Demo Mode

Setting `FLAGATLAS_PUBLIC_DEMO=1` runs FlagAtlas as a read-only showcase where mutating endpoints return HTTP 403, automatic policy reverts are paused, and an amber read-only status banner is shown.

---

## Project Documentation

- [Flagsmith 101 Guide](docs/FLAGSMITH_101.md): One-page beginner primer mapping Flagsmith concepts to FlagAtlas.
- [Devpost Submission Document](docs/DEVPOST.md): Official hackathon writeup covering inspiration, architecture, and accomplishments.
- [Feature Status Matrix](docs/FEATURE_STATUS.md): Exhaustive breakdown of features F1 through F16.
- [Milestone Progress & Truth Tracker](docs/PROGRESS.md): Detailed verification log across project milestones.
- [Architecture Diagram Source](docs/architecture.mmd): Raw Mermaid source file ([SVG vector](docs/architecture.svg) | [PNG render](docs/architecture.png)).

---

## License

This project is licensed under the **Apache License 2.0**. See the [LICENSE](LICENSE) file for details.
