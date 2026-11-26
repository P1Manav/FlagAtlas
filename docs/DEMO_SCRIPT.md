# FlagAtlas: 3-Minute Hackathon Demo Script

A step-by-step walkthrough demonstrating the security, analysis, and visualization control plane for self-hosted Flagsmith.

---

## 0:00 - 0:30 | Introduction & Architecture
- **Speaker**: "Welcome to **FlagAtlas**, the security control plane built on open-source self-hosted Flagsmith for Track 03. Feature flags are code deployments without compiler checks. When a developer leaks a key or turns off an auth guard, standard monitoring only detects the fallout after disaster strikes. FlagAtlas provides real-time detection, cryptographic ledger tracking, and guarded remediation."
- **Visual**: Show FlagAtlas Inventory dashboard at `http://127.0.0.1:5173`. Show the 20 seeded flags across development, staging, and production environments.

---

## 0:30 - 1:15 | The Incident: Leaking a Key & Disabling Payment Protection
- **Speaker**: "Let's simulate a real-world incident directly in Flagsmith. An engineer mistakenly turns off `payment_auth_required` in production and pastes a test token `sk_test_***` into the flag value."
- **Action**: In Flagsmith UI or via API, toggle `payment_auth_required` in production to `enabled: false` with value `sk_test_flagatlas_synthetic_9988776655443322`.
- **Detection**:
  1. FlagAtlas Collector detects the change via environment webhook or sync.
  2. The change is committed into the **append-only, SHA-256 hash-chained ledger**.
  3. **Leak Radar** immediately lights up: the fake test credential is flagged, its client exposure is mapped, and the raw secret is **strictly masked** (`sk_test_***`) across all displays.
  4. **Policy Violation Board** triggers `SEC-POL-001` violation: 'Payment protection flag must remain enabled in production'.

---

## 1:15 - 2:00 | Flow Routes, Attack Surface & Local AI Copilot
- **Speaker**: "How does this flag affect our live target application? Let's check Flow Routes and the Attack Surface graph."
- **Visuals**:
  1. **Interactive Flow Routes**: Shows that `/payment` is now in an unprotected active state, allowing unauthenticated transactions.
  2. **Attack Surface Graph**: Highlights the vulnerable payment endpoint and detects the UI-hidden yet API-open vulnerability on `/admin/stats`.
  3. **AI Copilot Chat**: Query: *"What is the security risk of disabling payment_auth_required?"*
     The local AI assistant answers with AST code citations (`demo-shop/app.py:142`), explains the financial fraud risk, notes the violation, and remains strictly read-only with template fallback support.

---

## 2:00 - 2:45 | Action Service Guarded Revert
- **Speaker**: "FlagAtlas enforces that AI and UI cannot arbitrarily mutate production. The **Action Service** is the sole authorized write component."
- **Action Workflow**:
  1. **Preview**: Generate preview diff. Action Service computes canonical SHA-256 `diff_hash` and validates that no unapplied database migrations block the change.
  2. **Approve**: The authenticated operator explicitly approves the exact `diff_hash`.
  3. **Apply**: Action Service re-checks live Flagsmith state for drift conflicts (409 on drift), executes the PATCH, and verifies live state.
- **Result**: `payment_auth_required` is restored to `enabled: true`.

---

## 2:45 - 3:00 | Cryptographic Ledger Verification & Closing
- **Speaker**: "Let's verify the audit chain."
- **Action**: Click **Verify Ledger Chain** in the Change Timeline.
- **Verification**: The SHA-256 hash chain from genesis block to the revert block is mathematically validated (`valid: true`).
- **Speaker**: "FlagAtlas turns Flagsmith into an enterprise-grade, policy-enforced, and cryptographically verifiable feature management control plane. Built with 100% FOSS tools and local models. Thank you!"
