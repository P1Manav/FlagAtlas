# FlagAtlas

**A Security, Analysis, and Visualization Control Plane for Self-Hosted Flagsmith**

[![Track](https://img.shields.io/badge/WeMakeDevs-Toggle_Wars_Track_03-blue.svg)](https://wemakedevs.org)
[![License](https://img.shields.io/badge/License-Apache_2.0-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-yellow.svg)](https://python.org)
[![React](https://img.shields.io/badge/React-19_TypeScript-blue.svg)](https://react.dev)
[![Tests](https://img.shields.io/badge/Tests-58%2F58_Passed-brightgreen.svg)]()
[![Zero Cloud LLM](https://img.shields.io/badge/AI-100%25_Local_(Ollama)-purple.svg)]()

> Built for the **WeMakeDevs "Toggle Wars" Hackathon (Track 03)**.  
> Transform your self-hosted **Flagsmith** deployment into a verifiable security, analysis, and visualization control plane featuring real-time attack surface discovery, cryptographic SHA-256 audit ledgers, policy auto-reverts, code tracing, and a local AI copilot.

---

## 📑 Table of Contents

- [Overview](#overview)
- [System Architecture](#system-architecture)
- [Key Features](#key-features)
- [Visual Tour & Screenshots](#visual-tour--screenshots)
- [Deep Flagsmith Integration](#deep-flagsmith-integration)
- [Honest Disclosure: Working with OSS Flagsmith](#honest-disclosure-working-with-oss-flagsmith)
- [Quickstart Guide](#quickstart-guide)
  - [Option A: Native Scripts (Recommended)](#option-a-native-scripts-recommended)
  - [Option B: Docker Compose](#option-b-docker-compose)
- [Security Model](#security-model)
- [Verification & Test Results](#verification--test-results)
- [Project Documentation](#project-documentation)
- [License](#license)

---

## 🎯 Overview

Feature flags give engineering teams superpowers — decoupling code deployment from feature release, enabling dark launches, and executing instant rollbacks. However, **feature flags are live production deployments operating without compiler checks, type verification, or automated test pipelines.**

A single misconfigured flag can bypass authentication, expose secret credentials, or crash downstream payment processors. In open-source self-hosted setups, teams often lack the enterprise audit logs, fine-grained change requests, and architectural visibility needed to prevent outages.

**FlagAtlas** is an intelligent, open-source security control plane purpose-built for self-hosted Flagsmith. It bridges the gap between feature management and security operations by continuously inspecting flag configurations, tracing code-level blast radiuses, enforcing cryptographic auditability, and providing guarded remediation.

---

## 🏗️ System Architecture

FlagAtlas sits alongside your self-hosted Flagsmith instance, monitoring configuration changes, scanning target application repositories with Python AST analysis, and serving a rich visual cockpit:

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

    USER --> UI
    UI --> API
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

## ✨ Key Features

### 1. 🛡️ The Guarded Action Service (Hero Workflow)
- **Zero Direct Writes**: Neither the web UI nor AI agents can arbitrarily write to Flagsmith.
- **4-Step Guarded Pipeline**:
  1. **Preview**: Computes exact before/after JSON diff, verifies database migrations via the Migration Gatekeeper, and generates a canonical SHA-256 `diff_hash`.
  2. **Approve**: An authorized operator explicitly approves the exact cryptographic `diff_hash`.
  3. **Apply with Drift Check**: Before writing to Flagsmith, checks for external state drift (returns HTTP 409 Conflict if modified externally), applies the PATCH, and verifies live state.
  4. **Safe Undo**: Every applied action can be reversed with a single click, complete with drift protection and reverse ledger entries.

### 2. ⛓️ Cryptographic SHA-256 Hash-Chained Ledger
- Appends every toggle, creation, value edit, and policy auto-revert to a local SQLite hash chain.
- Binds all columns (`version, seq, prev_hash, timestamp, event_type, actor, flag_name, environment, details`) into the block digest.
- Features a **Verify Ledger Chain** button in the UI that validates mathematical integrity from genesis to head in milliseconds.

### 3. 🎯 AST-Powered Attack Surface & Flow Routes
- Real Python AST parsing scans repository files to map feature flags to specific routes, functions, and line numbers (`file:line`).
- **Interactive Flow Routes**: Canvas powered by `@xyflow/react` displays routes as `active`, `blocked`, `unreachable`, or `vulnerable`. Interactive simulation lets operators preview route changes before toggling flags.
- **Attack Surface Graph**: Detects **UI-Hidden / API-Open** flaws (where a UI component is hidden when a flag is disabled, but the underlying REST endpoint remains accessible and unprotected). Validated via live sandbox misuse probes.

### 4. 🚨 Policy Engine with Live Auto-Revert & Loop Guard
- Declarative YAML policies enforce organizational guardrails (e.g. `forbid_enabled_in_env`, generic `invalid_state` rules like "B requires A", and approval requirements for payments).
- When a forbidden production toggle occurs, FlagAtlas initiates a **live auto-revert** via the Action Service using system actor `policy:<rule_id>`, records the rollback in the ledger, and updates the persistent `policy_violations` table.
- An intelligent **Loop Guard** halts remediation if flapping or external interference is detected.

### 5. 🤖 100% Local AI Copilot (Zero Cloud Calls)
- Built on local Ollama models (e.g., `llama3.2:3b` fitting in ~6 GB VRAM) with in-memory BM25 index and template fallbacks.
- Strictly read-only: explains flag risks and proposes remediation diffs, but cannot mutate Flagsmith state.
- Embeds clickable AST code citations directly in responses (e.g., `demo-shop/app.py:142`).

### 6. 🔍 Masked Leak Radar
- Proactively scans flag values across client and server environments for exposed API tokens, secrets, or keys.
- **Strict Masking Guarantee**: All secrets are systematically masked (`sk_test_***`) across all API responses, logs, and UI displays.

---

## 📸 Visual Tour & Screenshots

All 15 views are fully implemented and verified with automated UI tests:

| Feature | Screenshot | Description |
|---|---|---|
| **Feature Flag Inventory** | ![Inventory](docs/screenshots/02_inventory.png) | Real-time 20-flag inventory with risk badges, ownerless warnings, environment status switches, and slide-out Dossier. |
| **Flag Dossier** | ![Dossier](docs/screenshots/03_flag_dossier.png) | Deep contextual intelligence: AST code references (`file:line`), what it protects, failure modes, and dependency graph. |
| **The Action Drawer** | ![Action Drawer](docs/screenshots/04_action_drawer.png) | 4-step hero approval workflow: Preview diff, approve SHA-256 `diff_hash`, apply with drift check, and live verify. |
| **Flow Routes** | ![Flow Routes](docs/screenshots/05_flow_routes.png) | Interactive React Flow canvas showing route health with simulated flag override evaluation. |
| **Attack Surface Graph** | ![Attack Surface](docs/screenshots/06_attack_surface.png) | Multi-tier flags -> files -> endpoints graph detecting UI-hidden yet API-open vulnerabilities. |
| **Change Timeline & Ledger** | ![Timeline](docs/screenshots/07_timeline.png) | Chronological event scrub bar with one-click **Verify Ledger Chain** cryptographic validation. |
| **Leak Radar** | ![Leak Radar](docs/screenshots/08_leak_radar.png) | Secret credential exposure detection across client and server keys with strictly masked values (`sk_test_***`). |
| **Policy Violation Board** | ![Policy Board](docs/screenshots/09_policy_board.png) | Active rule violations showing live auto-revert badges, loop guards, and Action Service remediation. |
| **Local AI Copilot** | ![AI Copilot](docs/screenshots/10_ai_copilot.png) | Ollama-powered assistant with clickable `file:line` source citations and read-only safety guardrails. |
| **Incident Correlator** | ![Incidents](docs/screenshots/11_incidents.png) | Correlates runtime error surges to suspect flag changes using temporal proximity and AST callgraph weights. |
| **Constellation Map** | ![Constellation](docs/screenshots/12_constellation.png) | Force-directed graph revealing flag dependencies, shared file footprints, and ownerless hollow rings. |
| **Access & Permissions** | ![Access Graph](docs/screenshots/13_access_graph.png) | Visualizes real Flagsmith Admin API users, groups, and keys with honest OSS limitation disclosure. |
| **Targeting & Audiences** | ![Targeting](docs/screenshots/14_targeting.png) | Evaluates user segment rules and detects sensitive PII traits in rule conditions and descriptions. |
| **Lab & Gatekeeper** | ![Lab](docs/screenshots/15_lab_gatekeeper.png) | Sandbox misuse simulator, Postman diff viewer, component preview, and database migration gatekeeper. |

---

## 🔌 Deep Flagsmith Integration

FlagAtlas integrates comprehensively with open-source Flagsmith:

1. **Admin REST API**:
   - Manages projects, environments, flags, states, and segment rules.
   - Fetches users, groups, and API keys for access graph modeling.
2. **Flagsmith Client & Server SDKs**:
   - The `demo-shop` application consumes Flagsmith flags in real time via the official Python SDK to control checkout flows, payment authentication, and admin portals.
3. **Webhook Ingestion**:
   - The FlagAtlas Collector ingests live Flagsmith webhook events with HMAC signature verification and SHA-256 replay protection.
4. **Self-Flags**:
   - FlagAtlas uses its own Flagsmith feature flags (`flagatlas_ai_copilot_enabled`, `flagatlas_auto_revert_enabled`, `flagatlas_leak_radar_enabled`) to control its own internal subsystem capabilities!

---

## 🔍 Honest Disclosure: Working with OSS Flagsmith

Open-source Flagsmith is an outstanding, lightweight self-hosted platform. However, open-source editions naturally omit several enterprise SaaS features. FlagAtlas addresses these realities head-on without fabricating data:

| Capability | OSS Flagsmith Reality | How FlagAtlas Handles It |
|---|---|---|
| **Audit Log** | Not included in OSS edition. | FlagAtlas maintains an independent, append-only, SHA-256 hash-chained ledger. |
| **Change Requests / Approval** | Single project, no server-enforced approval flow. | FlagAtlas enforces the 4-step Action Service (Preview -> Approve -> Apply) at the control plane layer. |
| **Key Usage Metrics** | API keys do not provide `last_used` timestamps. | FlagAtlas returns `null` and displays an explicit `OSS Limitation` badge in the UI rather than inventing timestamps. |
| **Direct Dashboard Edits** | Direct edits on Flagsmith cannot be preemptively blocked. | FlagAtlas detects drift via webhooks and sync, records the event, and triggers policy auto-revert if forbidden. |

---

## 🚀 Quickstart Guide

### Option A: Native Scripts (Recommended)

Requires Python 3.11+, Node.js 18+, Docker (for Flagsmith & Postgres), and Ollama (optional).

#### Windows (PowerShell)
```powershell
# Run the automated bootstrap and launcher
.\scripts\start_local.ps1
```

#### Linux / macOS (Bash)
```bash
# Make executable and run
chmod +x ./scripts/start_local.sh
./scripts/start_local.sh
```

The script will automatically:
1. Verify Docker is running and spin up Flagsmith + PostgreSQL.
2. Create and activate a Python virtual environment (`.venv`).
3. Install backend, demo-shop, and test dependencies.
4. Run migrations and seed 20 feature flags.
5. Build and launch the Vite React frontend on `http://127.0.0.1:5173`.
6. Launch the FlagAtlas backend on `http://127.0.0.1:8100` and demo shop on `http://127.0.0.1:5000`.

---

### Option B: Docker Compose

To run the entire ecosystem in isolated containers:

```bash
docker compose up -d --build
```

- **FlagAtlas Web UI**: `http://127.0.0.1:5173` (or port 80)
- **FlagAtlas Backend API**: `http://127.0.0.1:8100`
- **Flagsmith Dashboard**: `http://127.0.0.1:8000`
- **Demo Shop**: `http://127.0.0.1:5000`

> [!NOTE]
> Docker Compose configuration (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `demo-shop/Dockerfile`) is fully defined with multi-stage builds and healthchecks. Native scripts (`scripts/start_local.ps1` and `scripts/start_local.sh`) provide the verified execution path on developer host environments.

---

## 🔒 Security Model

- **Authentication**: Constant-time bcrypt password hashing (`FLAGATLAS_ADMIN_PASSWORD_HASH`), IP-based login rate limiting (5 attempts/min), and `HttpOnly` `SameSite=Lax` cookies.
- **Fail-Closed Secrets**: In production (`FLAGATLAS_ENV=production`), FlagAtlas refuses to start if placeholder or default JWT secrets are detected.
- **Secret Masking**: All API responses and UI components mask credentials (`sk_test_***`).
- **No External Network Dependencies**: Operates entirely offline with local AI models (Ollama). Zero telemetry or external API leaks.

---

## 🧪 Verification & Test Results

FlagAtlas has been tested with automated test suites covering security, data derivation, and UI interactions:

```bash
# 1. Run Backend Security & Core Tests (21/21 Passed)
.\.venv\Scripts\python.exe -m pytest backend/tests

# 2. Run Demo Shop Target Tests (20/20 Passed)
.\.venv\Scripts\python.exe -m pytest demo-shop/tests

# 3. Run Playwright End-to-End UI Automation Tests (17/17 Passed)
.\.venv\Scripts\python.exe scripts/run_ui_tests.py

# 4. Run Full E2E Offline Invariant Suite (54 Passed, 207 Skipped, 0 Failed)
.\.venv\Scripts\python.exe -B -m pytest -c e2e/pytest.ini e2e
```

**Total Test Coverage: 58 / 58 Unit & UI Tests Passing (100%), 0 Failures Across Full 261 E2E Suite**

---

## 📚 Project Documentation

- [Master Demo Script](docs/DEMO_SCRIPT.md): 3-minute spoken demo walkthrough and 90-second speed-cut script.
- [Devpost Submission Document](docs/DEVPOST.md): Official hackathon writeup covering inspiration, architecture, and accomplishments.
- [Feature Status Matrix](docs/FEATURE_STATUS.md): Exhaustive breakdown of features F1 through F16.
- [Milestone Progress Tracker](docs/PROGRESS.md): Detailed verification log for Milestones M1, M2, M3, and M4.
- [Architecture Diagram Source](docs/architecture.mmd): Raw Mermaid source file.

---

## 📄 License

This project is licensed under the **Apache License 2.0**. See the [LICENSE](LICENSE) file for details.
