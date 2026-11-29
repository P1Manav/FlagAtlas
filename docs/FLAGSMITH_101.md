# Flagsmith 101: A Beginner's Visual Guide

Flagsmith is an open-source feature flag and remote configuration service. FlagAtlas sits beside your self-hosted Flagsmith instance to watch every change, check it against security policies, map where each flag is used in code, and provide guarded rollbacks.

---

## How Flagsmith Runs Locally (Read-Only Isolation)

In native mode, `flagsmith/` stays strictly read-only. `scripts/start_local.ps1 -WithFlagsmithUi` (or `scripts/start_local.sh --with-flagsmith-ui`) copies `flagsmith/frontend` into `.runtime/flagsmith-fe/`, builds the production bundle there, and serves the dashboard on **`http://127.0.0.1:8080`** while proxying `/api/v1/` to the Flagsmith API on **`http://127.0.0.1:8000`**.

- **Verified runtime:** Node `v24.14.0`, npm `11.9.0`
- **Build commands inside `.runtime/flagsmith-fe/`:**
  ```bash
  ENV=local npm run env
  npm run bundle
  NODE_ENV=production PORT=8080 ENV=local FLAGSMITH_PROXY_API_URL=http://127.0.0.1:8000 FLAGSMITH_API_URL=/api/v1/ USE_SECURE_COOKIES=false node ./api/index
  ```
- **Docker Compose mode:** serves both the Flagsmith dashboard and API on **`http://127.0.0.1:8000`** (`docker compose up -d --build`, requires Docker Desktop).

Sign in with `FLAGSMITH_ADMIN_EMAIL` and `FLAGSMITH_ADMIN_PASSWORD` from `.env`.

---

## Core Concepts & What FlagAtlas Does With Each

| Flagsmith Concept | What It Is in Flagsmith | What FlagAtlas Does With It |
|---|---|---|
| **Projects** | A container for one application's flags (`DemoShop` and `FlagAtlas Self-Flags`). | Collects flags from the target project (`DemoShop`) and reads module toggles from `FlagAtlas Self-Flags`. |
| **Environments** | Separate switchboards: `development`, `staging`, `production`. | Tracks per-environment states, enforces stricter policies on `production`, and restricts live preview toggles to `staging`. |
| **Features (Flags)** | On/off switches like `dark_mode_ui` or `payment_auth_required`. | Builds the Inventory, scans `demo-shop` for `file:line` references, scores risk, and computes Flow Routes & Attack Surface. |
| **Remote Config Values** | Values attached to a flag (`rate_limit_rpm = 60`, `fraud_scoring_strict = 0.75`). | Scans every value for leaked secrets or PII (masked in **Leak Radar**) and records value diffs in the SHA-256 ledger. |
| **Multivariate (A/B)** | Percentage-split variants (`checkout_banner_experiment`). | Tracks state changes and surfaces variant configurations in DemoShop's Flagsmith Inspector. |
| **Segments** | Audience rules (`vip_customers`, `beta_testers`, `sensitive_demographic_targeting`). | **Targeting** evaluates synthetic identities against segments and flags sensitive traits (health, income, age). |
| **Identities & Traits** | Individual users (`user_alice_vip`) and attributes (`tier=vip`). | Re-evaluated dynamically in DemoShop's identity switcher and used by FlagAtlas to estimate segment reach. |
| **API Keys** | Client keys (public, exclude server-only flags), Server keys (`ser.*`), Master API keys. | **Access Graph** audits users and keys (reporting `last_used` honestly as `null` in OSS), and **Leak Radar** flags secrets in client-visible flags. |
| **Webhooks** | Real-time HTTP POST notifications when a flag changes in Flagsmith. | FlagAtlas verifies the HMAC-SHA256 signature (`X-Flagsmith-Signature`), prevents replay, syncs the ledger, and triggers policy auto-reverts. |

---

## Navigating Your Local Flagsmith Dashboard (`http://127.0.0.1:8080`)

### 1. Projects (`DemoShop Org` -> `DemoShop`)
Shows the `DemoShop` project and environments (`development`, `staging`, `production`).

### 2. Features & Environments (`production` switchboard, remote config, tags)
Lists all seeded DemoShop flags with environment toggles, remote configuration values, and policy tags.

### 3. Segments (Audience rules & overrides)
Displays audience segment definitions (`vip_customers`, `beta_testers`, `sensitive_demographic_targeting`) and rule operators.

### 4. Identities (Seeded synthetic users & traits)
Lists seeded synthetic identities and traits evaluated against segment overrides.

### 5. Environment Settings (Client SDK key, Server keys, Webhooks)
Contains the client/server SDK keys and the HMAC webhook configuration pointing to FlagAtlas.
