# FlagAtlas: Master Hackathon Demo Script

A precise, high-impact demonstration walkthrough for **FlagAtlas** — the security, analysis, and visualization control plane for self-hosted Flagsmith (WeMakeDevs "Toggle Wars", Track 03).

---

## 🎬 3-Minute Master Walkthrough (Full Video)

### 0:00 - 0:25 | Setup, Security & Authentication
- **On Screen**: Browser opens to `http://127.0.0.1:5173/login`.
- **Spoken**:
  > *"Welcome to **FlagAtlas**, the security and visualization control plane for self-hosted Flagsmith. Feature flags are essentially live production deployments executing without compiler checks or runtime sandboxes. A single misconfiguration can expose customer data, disable authentication, or bypass billing. We built FlagAtlas to give engineering and security teams complete visibility, cryptographic accountability, and guarded remediation over their Flagsmith flags."*
- **UI Actions**:
  1. Show clean, modern login card with Shield icon.
  2. Enter admin credentials (`FLAGATLAS_ADMIN_USERNAME` / `FLAGATLAS_ADMIN_PASSWORD` from `.env`).
  3. Point out security hardening: constant-time bcrypt verification, `HttpOnly` `SameSite=Lax` session cookie, and IP-based rate limiting (5 attempts/min).
  4. Click **Sign In** -> Transition to **Start Here** onboarding checklist, then click **Inventory**.

---

### 0:25 - 0:55 | Feature Flag Inventory & Deep Dossier
- **On Screen**: `http://127.0.0.1:5173/inventory`
- **Spoken**:
  > *"Here is the FlagAtlas Inventory: 21 flags synced in real-time from our self-hosted Flagsmith engine across development, staging, and production. Notice our automated risk scoring, ownerless flag warnings, and environment status toggles. Let's inspect a mission-critical flag: `payment_auth_required`."*
- **UI Actions**:
  1. Filter by `payment` in the search bar.
  2. Click on the row for `payment_auth_required` to slide out the **Flag Dossier**.
  3. Highlight key dossier panels:
     - **Code References**: Pinpoints exact file and line (`demo-shop/app.py:133`) discovered by our Python `ast` + regex code scanner.
     - **What It Protects**: Financial checkout transaction integrity against unauthenticated POST requests.
     - **Effect of Absence & Failure Mode**: Immediate unauthorized payments accepted without signature validation.
     - **Dependencies & Leaks**: Explicit graph dependencies and current leak status.
     - **Audit Ledger**: Chronological change log for this specific flag.
  4. Close Dossier.

---

### 0:55 - 1:25 | The Hero Workflow: The Guarded Action Service
- **On Screen**: Inventory view -> click environment toggle for `new_checkout_flow` in staging.
- **Spoken**:
  > *"A fundamental security rule in FlagAtlas: **No direct UI or AI writes to Flagsmith**. The Action Service is the sole authorized writer, enforcing a 4-step guarded workflow: Preview, Approve, Apply with Drift Check, and Safe Undo."*
- **UI Actions**:
  1. Toggle `new_checkout_flow` from OFF to ON in `staging`.
  2. The **Action Drawer** slides open:
     - **Step 1: Preview Diff**: Shows exact before/after JSON diff, target environment, and computes canonical SHA-256 `diff_hash` (`e3b0c44...`). Migration gatekeeper confirms no unapplied database migrations.
     - **Step 2: Approve**: Click **Approve**. The operator signs off on the exact cryptographic `diff_hash`.
     - **Step 3: Apply**: Click **Apply Change**. The Action Service checks for concurrent drift on Flagsmith (returns 409 if changed externally), applies the PATCH, and verifies live state.
     - **Step 4: Verified Result & Undo**: Live state is confirmed! A green checkmark appears with the cryptographic ledger sequence number. Click **Undo Change** to showcase immediate rollback with drift protection.

---

### 1:25 - 1:50 | Interactive Flow Routes & Live Attack Surface
- **On Screen**: Navigate to `/flow`, then to `/attack-surface`.
- **Spoken**:
  > *"FlagAtlas doesn't just show list views; it maps how flags control your application runtime. In Flow Routes, our React Flow canvas maps scanned API endpoints to their governing flags. Let's simulate what happens if a flag is disabled."*
- **UI Actions**:
  1. On `/flow`: Click **Simulate: payment_auth_required OFF**. The `/payment` route instantly transitions to red `vulnerable` status!
  2. Click **Attack Surface** in the sidebar.
  3. Show the multi-tier graph: Flags -> Files -> Endpoints.
  4. Point to the highlighted flaw: `/admin/stats` has a **UI-Hidden / API-Open** vulnerability. Even though the frontend navigation link is hidden when `admin_panel_ui` is off, the underlying `/api/admin/stats` endpoint lacks server-side enforcement when `admin_api_guard` is off. A live sandbox probe validates the vulnerability in real time.

---

### 1:50 - 2:15 | Cryptographic Ledger Verification & Leak Radar
- **On Screen**: Navigate to `/timeline`, then to `/leaks`.
- **Spoken**:
  > *"OSS Flagsmith does not provide built-in tamper-proof audit logging. FlagAtlas solves this with an append-only, SHA-256 hash-chained ledger. Every event links to the previous block's digest."*
- **UI Actions**:
  1. In the **Change Timeline**: Scrub through events with play/pause and environment filters.
  2. Click the hero button: **Verify Ledger Chain**.
  3. A verification modal reveals mathematical validation of every block from genesis to head (`Chain Valid: 24/24 blocks verified`).
  4. Navigate to **Leak Radar**:
     - Shows exposed secrets detected in flag values across client and server environments.
     - Crucial security guarantee: All secrets are **strictly masked** (`sk_test_***`) across all displays and API endpoints. No raw keys are ever leaked into the browser.

---

### 2:15 - 2:35 | Policy Violation Board & Live Auto-Revert
- **On Screen**: Navigate to `/policy`.
- **Spoken**:
  > *"FlagAtlas features an active Policy Engine that enforces security rules such as 'Payment protection flags must remain enabled in production'. When a violation occurs, FlagAtlas doesn't just sound an alarm — it can safely auto-revert the violation through the Action Service."*
- **UI Actions**:
  1. Show `SEC-POL-001` on the Policy Board.
  2. Point out the `Auto-Reverted` badge and `Loop Guard: 1/5` indicator (preventing oscillation loops if an external script continuously flips a flag).
  3. Click **Fix with Action Service** to demonstrate manual policy remediation for non-auto-reverted findings.

---

### 2:35 - 2:50 | Local AI Copilot & Incident Rollback
- **On Screen**: Navigate to `/ai`, then to `/incidents`.
- **Spoken**:
  > *"When an outage occurs, FlagAtlas correlates runtime error spikes directly with feature flag changes using AST callgraph weights and temporal proximity."*
- **UI Actions**:
  1. In **AI Copilot**: Ask *"What happens if payment_auth_required is disabled?"*
  2. Point out that the copilot runs 100% locally via Ollama (or BM25 template fallback), cites exact code files (`demo-shop/app.py:142`) as clickable badges, and has strict read-only safety guardrails.
  3. Navigate to **Incidents**:
     - View error surge graph correlated with flag change timeline.
     - See `payment_auth_required` identified as the #1 suspect with 94% anomaly confidence.
     - Click **Propose Rollback** -> Pre-populates the Action Drawer for immediate one-click restoration.

---

### 2:50 - 3:00 | Constellation, Honest OSS Limits & Closing
- **On Screen**: Navigate to `/constellation` and `/access`.
- **Spoken**:
  > *"Finally, our Constellation Map reveals flag clustering, shared file risks, and ownerless rings. On the Access Graph, we display real Flagsmith Admin API groups and roles, with an honest callout of OSS limits like the absence of key `last_used` timestamps.*
  >
  > *FlagAtlas transforms self-hosted Flagsmith into an enterprise-grade, cryptographically audited, and visually intelligent control plane. 100% free, open-source, and local. Thank you!"*

---

## ⚡ 90-Second Speed-Cut Version

For lightning presentations or fast video reviews:

| Timestamp | Screen | Key Dialogue / Soundbite | Action |
|---|---|---|---|
| **0:00 - 0:15** | `/login` & `/inventory` | *"FlagAtlas turns self-hosted Flagsmith into a verifiable security control plane. 20 flags tracked with AST-driven risk scoring."* | Log in; filter inventory; click `payment_auth_required`. |
| **0:15 - 0:35** | Action Drawer | *"The Action Service is our sole authorized writer: Preview diff, approve SHA-256 hash, apply with drift check, and safe undo."* | Toggle flag; approve diff hash; apply; verify live state. |
| **0:35 - 0:50** | `/flow` & `/attack-surface` | *"Flow Routes and Attack Surface map real code endpoints to flags, detecting UI-hidden yet API-open vulnerabilities."* | Toggle simulated override; point out flawed `/admin/stats`. |
| **0:50 - 1:05** | `/timeline` & `/leaks` | *"OSS Flagsmith has no audit log. We built a SHA-256 hash-chained ledger. Watch us mathematically verify the chain."* | Click **Verify Ledger Chain** (valid!); show masked keys on Leak Radar. |
| **1:05 - 1:20** | `/policy` & `/incidents` | *"Our Policy Engine auto-reverts forbidden production toggles with loop guards, while Incidents correlates error surges to suspect flags."* | Show auto-revert badge; click **Propose Rollback**. |
| **1:20 - 1:30** | `/ai` & Summary | *"Local AI copilot with clickable code citations. Zero cloud dependencies. FlagAtlas: cryptographic feature flag security."* | Show AST citation click; conclude. |
