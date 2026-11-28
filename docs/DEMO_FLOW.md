# FlagAtlas Demo Flow (Beginner & Reviewer Walkthrough)

> A step-by-step plain-language guide to seeing **Flagsmith**, **DemoShop**, and **FlagAtlas** work together live on your machine.
>
> **Documentation Roles**:
> - `docs/DEMO_FLOW.md` (this file): Comprehensive walkthrough of what runs where, how features interact, what each page does, and how to verify everything locally.
> - `docs/DEMO_SCRIPT.md` / `docs/VIDEO_SCRIPT.md`: Timed presentation scripts (3-minute master and 90-second cuts) with verbatim narration and exact click paths for video recording.
> - `docs/FLAGSMITH_101.md`: Beginner-friendly conceptual primer on feature flags, environments, remote config, identities, and segments.

---

## 1. The idea in 60 seconds

Think of a big building with hundreds of light switches. Anyone with access can flip a switch and something changes instantly, with no builders and no waiting.

- **Flagsmith** is that control panel. Each switch is a **feature flag**. Flip one and a feature turns on or off in a live app, without redeploying the code.
- That is powerful and dangerous. If someone flips the wrong switch (turns off payment checks, pastes a secret key into a flag), the app is exposed. Flagsmith's open-source free version has no audit log, no change request workflow, and no approval gate.
- **FlagAtlas** is the security guard for the switches. It:
  1. **Watches** every change in Flagsmith (via HMAC-signed webhooks and periodic polling).
  2. **Records** every change in a tamper-evident logbook (the SHA-256 hash-chained ledger).
  3. **Checks** every change against YAML rules (policies), audits multivariate splits (Experiment Guard), and spots leaked secrets or PII (Leak Radar).
  4. **Shows** what the flag really controls in the code (which file, which line, which route via AST scanning).
  5. **Fixes safely:** any FlagAtlas remediation needs a preview, a diff-hash approval, a drift check, and live verification. Only FlagAtlas's **Action Service** writes back to Flagsmith from FlagAtlas.
- **DemoShop** is a simulated e-commerce store that uses the official Flagsmith Python SDK so you can see switches change a real app live and trigger realistic mistakes safely.

One honest limit to remember: FlagAtlas can detect and undo a bad change quickly. It cannot stop someone clicking a switch inside Flagsmith itself.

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
        ACT->>FS: PUT /api/v1/environments/{env}/feature-states/ (Revert state)
        FS-->>ACT: 200 OK (State restored)
        ACT->>LED: Record ACTION_APPLIED (seq N+1, verified)
        ACT-->>UI: Real-time notification & violation card updated
    else Compliant State
        POL->>LED: Record audit pass
    end
```

---

## 2. Words you will see

| Word | Meaning |
|---|---|
| Flag | An on/off switch for a feature (for example `dark_mode_ui`). |
| Environment | A separate set of switches: `development`, `staging`, `production`. `production` is the live store environment. |
| Remote config | A flag that carries a value (like `rate_limit_rpm = 60` or `fraud_scoring_strict = 0.75`), not just on/off. |
| Segment | A group of users (such as `vip_customers` or `beta_testers`) who get different flag states or values. |
| Identity / trait | One signed-in user and facts about them (for example `tier = vip`, `age = 34`). |
| A/B test (multivariate) | A flag with weighted variations (like `checkout_banner_experiment`: `control_banner`, `trust_badge_v1`, `express_badge_v2`). |
| Experiment Guard | Audits A/B tests for invalid weight sums, unauthorized production experiments on critical payment flags, and sensitive audience traits. |
| Webhook | Flagsmith telling FlagAtlas "something just changed" over an HMAC-SHA256 signed HTTP POST. |
| Ledger | FlagAtlas's append-only SQLite logbook. Each entry hashes the previous entry's hash, so rewriting history breaks the chain. |
| Policy | A YAML rule such as "payment protection must stay ON in production" or "`debug_mode` cannot stay ON in production". |
| Violation | A policy rule that is currently broken. |
| Diff hash | A SHA-256 fingerprint of an exact planned change. You approve that exact fingerprint so nothing else can slip through. |
| Drift | The flag changed in Flagsmith after you generated a preview. FlagAtlas refuses to apply and asks you to preview again. |
| Auto-revert | FlagAtlas puts a flag back via the Action Service when a rule enables `auto_revert: true`, guarded by a loop guard (`max_reverts` in a time window). |

---

## 3. What runs where

| What | Address | What it is |
|---|---|---|
| Flagsmith dashboard | http://127.0.0.1:8080 (Docker mode: http://127.0.0.1:8000) | The real Flagsmith control panel. Flip switches here. |
| Flagsmith API | http://127.0.0.1:8000 | What SDKs and FlagAtlas talk to. |
| DemoShop | http://127.0.0.1:8200 | The simulated storefront obeying live Flagsmith flags. |
| Scenario Lab | http://127.0.0.1:8200/lab | Buttons that play a careless engineer editing Flagsmith directly. |
| FlagAtlas dashboard | http://127.0.0.1:5173 | The security guard's dashboard (Start Here + 14 views). |
| FlagAtlas API docs | http://127.0.0.1:8100/docs | Interactive FastAPI Swagger docs. |
| Ollama (Local AI) | http://127.0.0.1:11434 | Local LLM (`qwen2.5:7b-instruct-q4_K_M`). If offline, AI Copilot uses deterministic BM25 + template answers. |
| Flag Postman CLI | `scripts/flag_postman.py` | Standalone CLI comparing live endpoint behavior with flags ON vs OFF. |

Login credentials are read from your local `.env` file (`FLAGATLAS_ADMIN_USERNAME` and `FLAGATLAS_ADMIN_PASSWORD` for FlagAtlas; `FLAGSMITH_ADMIN_EMAIL` and `FLAGSMITH_ADMIN_PASSWORD` for Flagsmith).

---

## 4. Before you start

1. Bring up the full stack in one command:
   - Windows PowerShell: `./scripts/demo_up.ps1`
   - Linux / macOS: `./scripts/demo_up.sh`
2. Open FlagAtlas at http://127.0.0.1:5173, sign in with your `.env` credentials, and stay on **Start Here**. Every item in the **Live Setup Checklist** should be green (`Local AI` shows `Local LLM (Ready)` if Ollama is running, or `Template Fallback (Ready)` if off — both are healthy).
3. Keep three browser tabs open side-by-side: **Flagsmith Dashboard** (`:8080`), **DemoShop** (`:8200`), and **FlagAtlas** (`:5173`).

```mermaid
flowchart TD
    classDef start fill:#0B1020,stroke:#00E5FF,stroke-width:2px,color:#EAF0FF;
    classDef decision fill:#111833,stroke:#E8B04B,stroke-width:1.5px,color:#EAF0FF;
    classDef active fill:#062319,stroke:#10B981,stroke-width:1.5px,color:#A7F3D0;
    classDef fallback fill:#1B1530,stroke:#A855F7,stroke-width:1.5px,color:#E9D5FF;
    classDef offline fill:#3B0B14,stroke:#F43F5E,stroke-width:1.5px,color:#FDA4AF;

    BOOT(["FlagAtlas Backend Startup"]):::start
    FETCH{"Poll Flagsmith Project<br/>for flagatlas_* flags?"}:::decision

    FS_OK["Flagsmith Online<br/>HTTP 200 with Feature States"]:::active
    FS_FAIL["Flagsmith Unreachable<br/>Network Timeout / Error"]:::offline

    PARSE["Parse Self-Flags & Age<br/>• flagatlas_ai_chat<br/>• flagatlas_leak_radar<br/>• flagatlas_constellation<br/>• flagatlas_flow_routes<br/>• flagatlas_export_mermaid"]:::active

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

![Start Here Setup Checklist](screenshots/baseline_00_start_here.png)

---

## Part A: Understand Flagsmith through the shop (about 10 minutes)

Goal: see that flipping a switch or editing a value in Flagsmith changes DemoShop within ~2 seconds.

1. **Look at the shop and open the Inspector.**
   Open http://127.0.0.1:8200/products. Notice every controlled UI area wears a small `"controlled by <flag_name>"` badge. Click **Flagsmith Inspector** in the header to open the side drawer showing:
   - Active identity & traits
   - Client SDK mode (Remote Evaluation) and Server SDK mode (Local Evaluation, 2s refresh)
   - Every flag's ON/OFF state, value, evaluation reason, `"Open in Flagsmith ->"` deep link, and `"Show me the code"` SDK snippet.

   ![DemoShop Flagsmith Inspector](screenshots/demoshop_inspector.png)

2. **Flip a live switch (`dark_mode_ui`).**
   In the Flagsmith dashboard (`http://127.0.0.1:8080`), open project **DemoShop** -> environment **production**. Find `dark_mode_ui` (seeded **ON** in baseline, giving the dark slate theme) and toggle it **OFF**. Within ~2 seconds (DemoShop polls `/api/flags/inspector` every 2s), the page switches to light mode and pops a `"flag changed: dark_mode_ui -> OFF"` toast. Toggle `dark_mode_ui` back **ON** and watch the dark theme return.

   ![DemoShop Products Showcase](screenshots/demoshop_products.png)

3. **Promo banner & "B needs A" rule (`new_checkout_flow` + `promo_discount_engine`).**
   In baseline production, both `new_checkout_flow` and `promo_discount_engine` are **ON**, so products show 10% discounted prices (`$59.00 -> $53.10`) and **Checkout v2** buttons. Turn `new_checkout_flow` **OFF** while leaving `promo_discount_engine` **ON**:
   - DemoShop displays an amber **"B needs A" configuration warning** banner explaining that `promo_discount_engine` requires `new_checkout_flow`, and `/checkout/new` returns HTTP 503.
   - Restore `new_checkout_flow` back to **ON**.

4. **Remote config (`rate_limit_rpm`, `fraud_scoring_strict`).**
   In Flagsmith production, change `rate_limit_rpm` from `60` to `5` (or inspect `fraud_scoring_strict` = `0.75`). DemoShop's **Store Status** widget on `/` displays both live remote-config numbers, and `POST /payment` actually enforces `rate_limit_rpm` (HTTP 429 on excess calls) and blocks high amounts when `fraud_scoring_strict` is enabled.

5. **A/B multivariate experiment (`checkout_banner_experiment`).**
   In Flagsmith production, inspect `checkout_banner_experiment` (variants `control_banner`, `trust_badge_v1`, `express_badge_v2`). The banner chip on `/products` displays whichever variant Flagsmith evaluated for the active identity.

6. **Different users, different results (Identities & Segments).**
   Use the **Identity switcher** dropdown in the DemoShop header:
   - Switch from **Guest (anonymous)** to **Alice (VIP + Beta)** (`user_alice_vip`, `tier=vip`). Because Alice matches Flagsmith's `vip_customers` segment override on `vip_pricing_override` (`vip_30_off`), prices immediately drop by 30% (`$59.00 -> $41.30`) and the Inspector updates why the tier applied.
   - Switch back to **Guest (anonymous)**.

7. **Reset if needed:** run `./scripts/demo_reset.ps1` (or click **Reset to Baseline** in Scenario Lab).

---

## Part B: FlagAtlas page tour (about 10 minutes)

Open http://127.0.0.1:5173 and sign in. The top navbar features 5 mega-menu groups (**Observe**, **Analyze**, **Defend**, **Intelligence**, **Lab**) and a secondary quick selector, plus a quick Command Palette accessible with `Ctrl+K` / `Cmd+K`. Every page has a **"What am I looking at?"** button in the top-right explaining what it shows, why it matters, and which Scenario Lab button populates it.

| Page | What it is | What to click / try | What you should see |
|---|---|---|---|
| **Start Here** | Cinematic 3D globe onboarding, live 8-item setup health checklist, 5 pillars bento grid, and architecture view | Click **Run Guided Tour** or **Re-check All** | Rotating 3D Three.js wireframe globe; all core checks green; `Local LLM (Ready)` or `Template Fallback (Ready)` |
| **Inventory** | Every Flagsmith flag across `development`, `staging`, `production` with deterministic risk scores | Search `payment`, click `payment_auth_required` | **Flag Dossier** drawer: exact `file:line` references from code scanner, environments, dependencies, history |
| **Flow Routes** | Dual views: Client-side Mermaid clustered flowchart + interactive React Flow canvas | Toggle between **Diagram View** and **Interactive View**; simulate toggles | Clustered subgraphs (Public, Checkout, Payment, Admin) and route states: active (green), blocked (slate), or vulnerable (red) |
| **Attack Surface** | Dual views: 3-tier Mermaid clustered flowchart + interactive React Flow Dagre layout | Toggle views; click `/admin/stats` or `/payment` | Highlights `UI-hidden / API-open` exposure, traces attack path, and inspects live flaw probes |
| **Experiment Guard** | Multivariate percentage split auditing, critical production tests, and sensitive trait detection | Open `/experiments` | Cards showing `checkout_banner_experiment` flagged with `EXP001_WEIGHT_SUM` (variants sum to 80% != 100%). After Scenario 9: `EXP003_SENSITIVE_TRAITS` (sensitive traits in audience) |
| **Change Timeline** | Append-only SHA-256 hash-chained logbook with playback controls | Click **Verify Ledger Chain** (and **Verify Tamper Demo Copy** after Scenario 8) | Valid chain (`head_hash` shown); broken `seq` shown on tampered copy |
| **Leak Radar** | Scans flag names, descriptions, and values for synthetic secrets, PII, and denylist codenames | Open before or after Scenario 1 | Values appear masked (`sk_t...***...3322`), never raw secrets |
| **Policy Board** | Evaluates `policies/default.yaml` rules across environments | Open after Scenarios 1–4, then click **Fix with Action Service** | Violations with severity (`CRITICAL`/`HIGH`), rule ID, `Auto-Reverted` / `Loop-Guarded` badges |
| **AI Copilot** | Local read-only Q&A assistant using BM25 + template answers (or local Ollama if running) | Ask *"What is the security risk of payment_auth_required being off?"* | Grounded answer with clickable `file:line` citations; strictly read-only |
| **Incidents** | Correlates `/api/incidents/ingest` runtime errors with recent ledger flag changes & scanner files | Open after Scenario 5 or manual `curl` | Suspect flags ranked with confidence score (88–98%) and rollback preview button |
| **Constellation Map** | 3 views: 3D WebGL starfield, high-contrast 2D Canvas, and Mermaid cluster overview | Toggle between **3D WebGL Space**, **2D Canvas**, and **Mermaid Clusters** | Glowing 3D stars with emissive materials, planetary rings for ownerless flags, text sprite labels, and 800-particle starfield |
| **Access Graph** | Organisation users, groups, and master API keys queried from Flagsmith Admin API | Review roles & keys table | Lists real org users/keys; honestly notes Flagsmith OSS does not expose API key `last_used` timestamps |
| **Targeting** | Segments, identity trait distribution, and sensitive-trait audit | Open after Scenario 6 | Flags segments targeting age, health/medical, income, or salary traits |
| **Preview & Lab** | Safe localhost-only Sandbox probes, Migration Gatekeeper, Flag Postman diff, and live DemoShop iframe | Click **Run Sandbox Probe** or **Check Unapplied Migrations** | Real HTTP findings per endpoint and migration status (`0003_future_unapplied_table` unapplied) |

![Inventory Dossier](screenshots/03_flag_dossier.png)

---

## Part C: The incident story (the main demo, about 5 minutes)

Open **Scenario Lab** at http://127.0.0.1:8200/lab. Every Run button is explicitly labelled **"Simulated rogue edit made directly in Flagsmith"** — it edits Flagsmith directly like a careless engineer outside FlagAtlas.

![Scenario Lab](screenshots/demoshop_lab.png)

1. **Scenario 1 — Leak a key + disable payment guard.**
   Click **Run Scenario 1** (or `python scripts/demo_scenarios.py 1`). It turns `payment_auth_required` **OFF** in Flagsmith production and puts a synthetic key `sk_test_flagatlas_synthetic_9988776655443322` into `stripe_webhook_secret_ref`.
   Within seconds (via HMAC webhook / sync), switch to FlagAtlas:
   - **Change Timeline**: two new hash-chained `FLAG_UPDATED` entries.
   - **Leak Radar**: synthetic secret flagged and masked (`sk_t...***...3322`), noting client exposure via `/api/flags/client`.
   - **Policy Board**: critical violation (`payment_flags_require_approval`).
   - **Flow Routes** & **Attack Surface**: `/payment` turns red (`vulnerable`).
   - Back in **DemoShop** at `/payment`, a red **"UNPROTECTED"** ribbon appears and an unauthenticated synthetic payment succeeds without login.

   ![Policy Board Violations](screenshots/after_09_policy_board.png)
   ![Leak Radar Masked Findings](screenshots/after_08_leak_radar.png)
   ![Flow Routes After Scenario 1](screenshots/after_05_flow_routes.png)

2. **Scenario 2 — Debug in production (auto-revert + loop guard).**
   Run **Scenario 2**. It turns `debug_mode` **ON** in production. When FlagAtlas syncs/evaluates policies (`auto_revert: true` on `no_debug_in_production`), the Action Service automatically reverts `debug_mode` back **OFF** and records `POLICY_AUTO_REVERT` in the ledger. Run Scenario 2 three times within 10 minutes: after 2 auto-reverts, the **loop guard** halts automatic reverts and raises a `Loop-Guarded Cooldown` violation instead of fighting an engineer forever.

3. **Scenario 3 — B needs A (broken dependency).**
   Run **Scenario 3**. It enables `promo_discount_engine` while disabling `new_checkout_flow`. Both DemoShop (`/products`) and FlagAtlas (**Policy Board** -> `promo_requires_new_checkout` + **Constellation Map**) immediately highlight the broken prerequisite.

4. **Scenario 4 — UI hidden, API open.**
   Run **Scenario 4**. `admin_panel_ui` is **OFF** and `admin_api_guard` is **OFF**. The Admin link vanishes from DemoShop's UI, yet DemoShop `/admin/stats` remains open (HTTP 200). FlagAtlas **Attack Surface** confirms the exposure with a live probe.

   ![Attack Surface After Scenarios](screenshots/after_06_attack_surface.png)

5. **Scenario 5 — Payment error burst (Incident correlation).**
   Run **Scenario 5** right after Scenario 1. DemoShop records simulated `/payment` failures and sends an error event to `/api/incidents/ingest`. Open **Incidents** in FlagAtlas: `payment_auth_required` ranks first by temporal proximity + code-scanner route linkage, with a one-click rollback proposal.

   You can also trigger incident ingestion manually with `curl`:
   ```bash
   curl -X POST http://127.0.0.1:8100/api/incidents/ingest \
     -H "Content-Type: application/json" \
     -d '{
       "service": "demo-shop",
       "endpoint": "/payment",
       "status_code": 500,
       "message": "Payment gateway timeout surge",
       "environment": "production"
     }'
   ```
   FlagAtlas immediately ingests the incident, correlates recent ledger flag modifications with AST scanned route guards, and returns suspect flags ranked with confidence scores and a rollback proposal.

   ![Incidents Ranked Suspects](screenshots/after_11_incidents.png)

6. **Scenario 6 — Sensitive targeting segment.**
   Run **Scenario 6**. It creates `sensitive_salary_medical_probe` in Flagsmith targeting `medical_condition` and `salary_band`. Open **Targeting** in FlagAtlas to see the privacy audit warning.

   ![Targeting Sensitive Segments](screenshots/after_14_targeting.png)

7. **Scenario 7 — Migration gatekeeper.**
   Run **Scenario 7**. It asks `/api/actions/preview` to enable `unapplied_db_schema_gate`, which requires unapplied migration `0003_future_unapplied_table`. FlagAtlas returns `blocked: true`, refusing to apply until the migration exists in `demo-shop/demoshop.db`.

8. **Scenario 8 — Tamper proof on a DB copy.**
   Run **Scenario 8**. It creates a copy of `.runtime/flagatlas.db` as `flagatlas_tamper_copy.db`, alters a historical row's actor, and proves the SHA-256 chain is broken at that exact sequence number.

   ```mermaid
   flowchart LR
       classDef block fill:#0B1020,stroke:#00E5FF,stroke-width:1.5px,color:#EAF0FF;
       classDef head fill:#111833,stroke:#E8B04B,stroke-width:2px,color:#E8B04B;
       classDef tamper fill:#3B0B14,stroke:#F43F5E,stroke-width:2px,stroke-dasharray: 4 4,color:#FDA4AF;
       classDef verified fill:#062319,stroke:#10B981,stroke-width:1.5px,color:#A7F3D0;

       GEN["Block #0<br/><b>Genesis Anchor</b><br/><code>prev_hash: 00000000</code><br/><code>hash: 8f4a...e102</code>"]:::verified
       B1["Block #1<br/><b>Flag Created</b><br/><code>flag: checkout_v2</code><br/><code>hash: 4c1d...9a21</code>"]:::block
       B2["Block #2<br/><b>State Toggled</b><br/><code>env: production (ON)</code><br/><code>hash: 7b9e...3f14</code>"]:::block
       B3["Block #3<br/><b>Action Reverted</b><br/><code>reason: POL-001</code><br/><code>hash: 2a8f...6c90</code>"]:::block
       HEAD["<b>Head Pointer</b><br/><code>seq: 3</code><br/><code>head_hash: 2a8f...6c90</code>"]:::head

       GEN -->|SHA-256 binding| B1
       B1 -->|prev_hash: 8f4a...| B2
       B2 -->|prev_hash: 4c1d...| B3
       B3 -.->|Verified reference| HEAD

       subgraph TamperCheck["Cryptographic Verification Engine"]
           direction TB
           CHECK["Compute H(seq + prev_hash + payload)<br/>Assert H == entry_hash"]:::verified
           TAMPER["Tampered Record at #2<br/><code>Hash mismatch!</code><br/>Broken chain downstream"]:::tamper
       end

       B2 -.-> CHECK
       CHECK -.->|If payload altered| TAMPER
   ```

9. **Scenario 9 — Dangerous Experiment Guard Audit.**
   Run **Scenario 9** (or `python scripts/demo_scenarios.py 9`). It injects restricted audience traits (`salary` and `income`) into the seeded `checkout_banner_experiment`, which already suffers from an incomplete 80% weight allocation. Switch to FlagAtlas **Experiment Guard** (`/experiments`):
   - **Rule EXP001**: Invalid experiment weight allocation (variants sum to 80% != 100%).
   - **Rule EXP003**: Restricted sensitive audience traits (`salary`, `income`) detected.
   - Experiment risk score jumps to **50 / At Risk**.

---

## Part D: The guarded fix (the hero moment, about 3 minutes)

1. On **Policy Board**, click **Fix with Action Service ->** on the `payment_auth_required` violation (or click **Action Service** in the top bar).
2. Walk through the **Action Drawer**:
   - **Step 1 — Preview:** when opened from Policy Board, the drawer automatically generates the preview (no extra click needed), showing exact before/after state, computed SHA-256 `diff_hash` fingerprint, and Database Migration Gatekeeper status (`PASS` or `BLOCK`). If opened manually from the top bar, fill the flag details and click **Generate Action Preview**.
   - **Step 2 — Approve:** click **Approve Diff Hash** to bind your authenticated approval (`POST /api/actions/approve`) to that exact fingerprint.
   - **Step 3 — Apply:** click **Apply & Verify Live**. FlagAtlas performs a live Flagsmith **drift check** (confirming nothing changed out-of-band since preview), writes via Flagsmith Admin API, re-reads Flagsmith to verify the change took effect, and writes `ACTION_APPLIED` to the ledger.
   - **Step 4 — Undo / Drift Guard:** displays **Applied & Cryptographically Verified**, the ledger sequence number, and an **Undo This Change (Safe Drift Check)** button.
3. Confirm in **Flagsmith Dashboard** (`:8080`) that `payment_auth_required` is **ON** again, and open DemoShop `/payment` to see the red `"UNPROTECTED"` ribbon disappear.
4. Optional drift demo: generate a Preview, flip that same flag in Flagsmith directly, then click **Apply & Verify Live** — FlagAtlas aborts with HTTP `409 Conflict` (`Live Flagsmith state drifted since preview`).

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

    Approved --> Expired: Token TTL elapsed (>60s)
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

![Action Drawer Preview & Apply](screenshots/04_action_drawer.png)

---

## Part E: Differential Testing with Flag Postman CLI

FlagAtlas includes a standalone CLI tool, **Flag Postman**, for differential response testing of live application endpoints under different feature flag states.

Run the following command to test DemoShop's `/products` endpoint with `dark_mode_ui`:

```bash
python scripts/flag_postman.py -t http://127.0.0.1:8200 -e /products -f dark_mode_ui --environment production
```

**Expected Terminal Output:**

```text
=======================================================
Flag Postman Diff Report: Flag 'dark_mode_ui'
Target: http://127.0.0.1:8200/products (Env: production)
=======================================================
HTTP Status:  Baseline (ENABLED): 200  <--->  Toggled (DISABLED): 200
Latency:      Baseline (ENABLED): 126.54ms <---> Toggled (DISABLED): 26.33ms
Body Hash:    Baseline (ENABLED): 751204bb4a52 <---> Toggled (DISABLED): ec04005ae125
Header Diff:
  Changed: ['content-length']
[+] State verified restored via Action Service (Ledger Entry IDs: #257, #258)
Verdict: DIFFERENCES DETECTED
```

Notice that Flag Postman:
1. Probes the baseline endpoint state.
2. Toggles the flag safely through the Action Service preview/approve/apply pipeline.
3. Captures the toggled response diff (status, latency, body hash, and headers).
4. **Guarantees cleanup**: restores the original flag state in a `finally` block and verifies the restoration against the ledger.

---

## Part F: 3-minute video order

1. **0:00** State the idea: flags are live switches; one bad click in free Flagsmith leaves no audit log or approval gate.
2. **0:20** Show **Flagsmith Dashboard (`:8080`)** + **DemoShop (`:8200`)** + **Flagsmith Inspector**: toggle `dark_mode_ui` and watch DemoShop flip live with a toast.
3. **0:50** Run **Scenario 1** in Scenario Lab (`:8200/lab`). Show **Change Timeline**, **Leak Radar** (masked `sk_test_***`), and **Policy Board**.
4. **1:30** Show **Flow Routes** (`/payment` red), **Attack Surface**, and **AI Copilot** answering with genuine `file:line` AST citations.
5. **2:00** Use **Action Drawer** (Preview -> Approve -> Apply -> Verified), then confirm DemoShop `/payment` is protected again.
6. **2:30** Show **Experiment Guard** (/experiments) with the 80% weight allocation finding and sensitive traits.
7. **2:45** Run **Scenario 8** + **Verify Ledger Chain** on Change Timeline. Close with: *"Detects fast, fixes safely, proves history."*

Keep a 90-second cut by skipping Part A's multi-flag tour and AI Copilot. Always run **Reset to Baseline** before recording.

---

## Part G: Reset between runs

Click **Reset to Baseline** in Scenario Lab (http://127.0.0.1:8200/lab), or run `./scripts/demo_reset.ps1` (`./scripts/demo_reset.sh` on Linux/macOS). It:
- Restores all seeded DemoShop flag states across `development`, `staging`, and `production` via the Action Service (`patch_feature_state`)
- Restores `checkout_banner_experiment` description if modified by Scenario 9
- Removes any temporary Scenario 6 segment and Scenario 8 tamper copy DB
- Clears transient incidents, open violations, and loop-guard cooldown counters
- Appends a valid `DEMO_RESET` cryptographic entry to the SHA-256 ledger and verifies chain integrity (safe and idempotent to run repeatedly).

---

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| FlagAtlas pages look empty | Nothing risky has happened yet (Policy Board, Incidents, Leak Radar, Targeting populate after Part C scenarios), or collector hasn't synced. Open **Scenario Lab** (`:8200/lab`) and run Scenarios 1–9, or click the Sync button in the FlagAtlas top bar. |
| Flagsmith dashboard does not load at `:8080` | Native mode requires `--with-flagsmith-ui` (`./scripts/demo_up.ps1` passes `-WithFlagsmithUi` automatically and builds/serves `.runtime/flagsmith-fe/`). In Docker Compose mode, Flagsmith UI is served directly on `:8000`. |
| Login fails or returns HTTP 429 | Check `.env` for `FLAGATLAS_ADMIN_USERNAME` / `FLAGATLAS_ADMIN_PASSWORD` (`FLAGSMITH_ADMIN_EMAIL` / `FLAGSMITH_ADMIN_PASSWORD` for Flagsmith). More than 5 bad FlagAtlas logins in 60s triggers rate limiting — wait 60 seconds. |
| Change in Flagsmith not showing in FlagAtlas | Check **Start Here -> Flagsmith Webhook Registered**; if missing, run `python scripts/seed.py`. FlagAtlas also polls self-flags every ~10s and full snapshots every ~30s, or click **Sync** in the top bar. |
| AI Copilot says `template_fallback` | Ollama is offline or model not pulled. Deterministic BM25 + template answers are expected, accurate, and work offline. If Ollama is running (`llama3.2:3b` or `qwen2.5:7b-instruct-q4_K_M`), it automatically switches to local model inference. |
| Action Apply says `409 Conflict` | **Drift protection**: the flag changed in Flagsmith after your preview was created, or Migration Gatekeeper blocked an unapplied migration. Generate a fresh preview (or check Migrations status). |
| DemoShop does not change after a Flagsmith flip | Wait ~2–3 seconds (DemoShop SDK cache + 2s Inspector poll), confirm you edited the **production** environment in Flagsmith, and check the **Flagsmith Inspector** panel to see the active evaluated identity and value. |

---

## Honest limitations (say these out loud)

- Flagsmith's open-source free version has no persistent audit log, no RBAC roles, and no native change approvals. FlagAtlas maintains its own SQLite ledger and Action Service approval flow.
- FlagAtlas detects and auto-reverts (where configured) after a direct edit in Flagsmith; it cannot block a user clicking a toggle inside Flagsmith itself.
- Open-source Flagsmith does not expose API key `last_used` timestamps, so Access Graph explicitly labels key usage as unavailable (`oss_limitation`).
- Incident suspect ranking is deterministic correlation (temporal change proximity + code-scanner route matching), not formal causal proof.
- Secrets, users, and shopper traits used in DemoShop and scenarios are 100% synthetic.
- Policy rules detect violations; the local AI Copilot only explains and suggests (never executes writes).
- Code scanning uses Python's `ast` module for `.py` files and deterministic regex matchers for `.js`/`.ts`/`.tsx`/`.html`/Jinja templates.

---

Verified on 2026-11-28 by running Parts A, B, C, D, E, F, and G live against the native Windows stack (`http://127.0.0.1:8080`, `:8000`, `:8200`, `:8100`, `:5173`, Ollama `:11434` with `qwen2.5:7b-instruct-q4_K_M` on NVIDIA RTX 3060 Ti) and executing Scenarios 1–9 (`demo_up`/`start_local` native mode + Playwright walkthrough + `flag_postman.py` + `demo_reset`); not verified: Docker Compose deployment (`docker` CLI is not installed on this machine).
