# FlagAtlas: Master Hackathon Demo Script (3-Minute Presentation)

A precise, high-impact demonstration script and shot list for **FlagAtlas** — the security, analysis, and visualization control plane for self-hosted Flagsmith (WeMakeDevs "Toggle Wars", Track 03: "Build on Open Source Flagsmith").

---

## 🎬 3-Minute Master Walkthrough Shot List

| Timing | Segment | Target URL / View | Core Narration & On-Screen Click Path |
|---|---|---|---|
| **0:00 – 0:35** | **Rogue Edit Detection, Policy Engine & Guarded Revert** | `Flagsmith UI (:8080)` & `/policies` | **Hook**: Direct rogue dashboard edit in Flagsmith on production `payment_auth_required`. Switch to FlagAtlas: Webhook detects change in < 1s, triggers `POL-001` violation, and executes guarded auto-revert through Action Service. Show loop guard counter (`1/5`). |
| **0:35 – 1:05** | **Action Service & Cryptographic Ledger Chain** | `/inventory` & `/timeline` | The Action Service is the **only** write path to Flagsmith. Demonstrate 4-step workflow: Preview -> Approve canonical `diff_hash` -> Apply with live drift check (HTTP 409 guard) -> Safe Undo. Navigate to Change Timeline and click **Verify Ledger Chain** to cryptographically prove SHA-256 block chain integrity from genesis to head. |
| **1:05 – 1:40** | **Attack Surface Real Graph (`@xyflow/react`)** | `/attack` | Three-tier interactive topological graph: Flags (cyan) → Source Files (indigo) → Exposed Endpoints (category-colored). Click vulnerable `/admin/stats` endpoint: dims unrelated nodes and traces full path (`flag:admin_api_guard` → `demo-shop/app.py` → `endpoint:/admin/stats`). Live sandbox probe validates UI-hidden but API-open vulnerability in real time. |
| **1:40 – 2:10** | **Local AI Copilot (Zero Cloud Calls)** | `/ai` | Ask: *"What is the blast radius if payment_auth_required is disabled?"*. Response runs 100% locally on Ollama (or BM25 template fallback), constructs evidence pack `E1..En`, cites genuine AST references (`demo-shop/app.py:490`), and proposes remediation without ever directly mutating Flagsmith. |
| **2:10 – 2:35** | **Unified Incident Replay & Error Spike Timeline** | `/incidents` | Incident Replay tab: Recharts error-rate area chart with vertical flag-change markers. Scrub through timeline: see flag toggle marker immediately precede production 500 error surge. Click suspect flag (`payment_auth_required`, 88% confidence) and click **Propose Rollback** to open Action Service drawer. |
| **2:35 – 3:00** | **Experiment Guard & Honest OSS Closing** | `/experiments` & `/access` | Experiment Guard audits multivariate splits: flags `checkout_banner_experiment` (allocations sum to 80% != 100%), sensitive trait targeting (`salary`), and unmasked credential leaks. Conclude on Access Graph with honest disclosure of OSS Flagsmith limits (`last_used: null`). |

---

## 🎙️ Verbatim Voiceover & Action Guide

### Segment 1: Rogue Edit, Policy Auto-Revert & Loop Guard (0:00 - 0:35)
- **Visual**: Start in Flagsmith OSS Dashboard (`:8080`) or FlagAtlas `/policies`.
- **Action**:
  1. In Flagsmith dashboard, disable `payment_auth_required` directly in the `production` environment.
  2. Switch to FlagAtlas `/policies`.
  3. Show the instant detection toast: `"Policy Violation Detected: POL-001 (Production Payment Protection)"`.
  4. Point to the violation card: `Status: Auto-Reverted` via system actor `policy:POL-001`.
  5. Point to the **Loop Guard**: `Enforcements: 1/5` (prevents oscillation flap if an external CI script keeps fighting the policy).
- **Voiceover**:
  > *"Welcome to **FlagAtlas**, the security control plane for self-hosted Flagsmith. In feature flag management, flags operate directly in production without compilers or test harnesses. In Flagsmith OSS, there are no enterprise approval gates or change requests — anyone with dashboard access can flip a production flag.*
  >
  > *Watch this: an operator directly disables `payment_auth_required` in Flagsmith. In less than a second, FlagAtlas ingests the webhook, detects a critical policy violation, and safely auto-reverts the rogue change through our Action Service, with an active Loop Guard preventing oscillation."*

---

### Segment 2: The Guarded Action Service & SHA-256 Ledger (0:35 - 1:05)
- **Visual**: Navigate to `/inventory`, click toggle on `new_checkout_flow` in staging.
- **Action**:
  1. The **Action Drawer** slides open.
  2. Point out **Step 1: Preview**: Shows exact JSON diff and canonical SHA-256 `diff_hash` (`e3b0c44...`).
  3. Click **Approve**: Operator signs off on the specific hash.
  4. Click **Apply Change**: Action Service verifies no concurrent drift has occurred on Flagsmith, applies the patch, and verifies live state.
  5. Click **Undo Change**: Instant, safe rollback.
  6. Navigate to `/timeline` and click **Verify Ledger Chain**. Show mathematical confirmation modal.
- **Voiceover**:
  > *"Rule number one in FlagAtlas: **No direct writes to Flagsmith**. Every mutation flows through our guarded Action Service: Preview, Approve exact diff hash, Apply with drift checking, and verified rollback.*
  >
  > *Because open-source Flagsmith does not have built-in audit logging, FlagAtlas maintains an independent, append-only, SHA-256 hash-chained ledger. Watch as we click **Verify Ledger Chain** — every block from genesis to head is cryptographically validated in real time."*

---

### Segment 3: Attack Surface Real Graph (`@xyflow/react`) (1:05 - 1:40)
- **Visual**: Navigate to `/attack`.
- **Action**:
  1. Show the full 3-tier graph rendered with `@xyflow/react`: Feature Flags on left, Scanned Source Files in middle, Exposed Endpoints on right.
  2. Click on the red glowing node `endpoint:/admin/stats`.
  3. Watch the graph automatically dim all unrelated nodes and highlight the full path: `flag:admin_api_guard` → `demo-shop/app.py` → `endpoint:/admin/stats`.
  4. Show the **Evidence Inspector Side Panel**: lists AST code reference and live probe result (`HTTP 200 OPEN (VULNERABLE)`).
- **Voiceover**:
  > *"Next, our Attack Surface graph. Powered by our generic Python AST scanner and React Flow, this maps flags to files to endpoints.*
  >
  > *Notice this red glowing endpoint: `/admin/stats`. Clicking it dims the entire graph and traces the full path. Our live sandbox probe uncovered a critical **UI-Hidden but API-Open** flaw: even when the UI hides the admin dashboard button, the backend API endpoint remains completely open and unauthenticated."*

---

### Segment 4: Local AI Copilot & Evidence Pack (1:40 - 2:10)
- **Visual**: Navigate to `/ai`.
- **Action**:
  1. Type or click prompt: *"What is the blast radius if payment_auth_required is disabled?"*.
  2. Show response stream with `Local LLM: llama3.2:3b` badge.
  3. Highlight verified `file:line` citation badge (`demo-shop/app.py:490`). Click it to show file reference.
  4. Point out the AI proposal card with a "Preview in Action Service" button — note that the model cannot directly apply changes.
- **Voiceover**:
  > *"For incident triage, FlagAtlas includes a 100% local AI copilot running on Ollama with zero external cloud calls. We feed the model a numbered evidence pack of AST scan data and ledger events.*
  >
  > *Every citation links to genuine code locations — never fabricated line numbers. The copilot explains risks and can propose an Action Service preview, but strict safety rules prevent the AI from ever directly approving or applying changes."*

---

### Segment 5: Unified Incident Replay & Rollback (2:10 - 2:35)
- **Visual**: Navigate to `/incidents` (Incident Replay tab).
- **Action**:
  1. Show the Recharts error surge volume area chart with vertical cyan flag-change reference markers.
  2. Click Play on the scrubber: steps through time, showing the flag change event marker immediately precede the 500 error burst.
  3. Click on the top suspect flag: `payment_auth_required` (Confidence: 88%).
  4. Click **Propose Rollback in Action Service** -> Action Drawer pre-populates the inverse diff.
- **Voiceover**:
  > *"When an outage strikes, our new **Incident Replay** correlates error spikes with flag modifications on a unified time axis. Scrubbing through the timeline, we clearly see a flag change marker directly preceding the payment error surge.*
  >
  > *FlagAtlas scores `payment_auth_required` with 88% confidence based on AST route matching and temporal proximity. One click on **Propose Rollback** opens the Action Service to restore the safe state."*

---

### Segment 6: Experiment Guard & Closing (2:35 - 3:00)
- **Visual**: Navigate to `/experiments`, then briefly to `/access`.
- **Action**:
  1. On `/experiments`: Show multivariate experiment cards with horizontal allocation bars.
  2. Highlight findings: `checkout_banner_experiment` variant weights sum to 80% instead of 100%, and audience targeting uses sensitive PII traits (`salary`).
  3. Switch to `/access`: Show honest disclosure badge: `last_used: null (OSS Limitation)`.
- **Voiceover**:
  > *"Finally, built specifically for the Flagsmith Experimentation Hackathon: **Experiment Guard**. It audits multivariate experiments for invalid weight sums, unauthorized production split tests on critical payment flags, and sensitive audience traits like salary.*
  >
  > *We believe in complete transparency: on our Access Graph, unexposed fields like API key `last_used` are honestly shown as null, rather than invented.*
  >
  > *FlagAtlas transforms self-hosted Flagsmith into an enterprise-grade, cryptographically audited, and visually intelligent control plane. 100% free, local, and open-source. Thank you!"*

---

## 📋 Click-Path Quick Reference for Recording

1. **Browser Tab 1**: FlagAtlas (`http://127.0.0.1:5173`)
2. **Browser Tab 2**: Flagsmith Dashboard (`http://127.0.0.1:8080`)
3. **Browser Tab 3**: DemoShop (`http://127.0.0.1:8200`)
4. **Click Sequence**:
   - `0:00`: Flagsmith UI → flip `payment_auth_required` OFF → switch to FlagAtlas `/policies` (see auto-revert).
   - `0:35`: `/inventory` → toggle `new_checkout_flow` → Action Drawer (Preview, Approve, Apply, Undo) → `/timeline` (Verify Chain).
   - `1:05`: `/attack` → click `/admin/stats` node (path highlight & evidence panel).
   - `1:40`: `/ai` → ask payment question → show AST badge & proposal.
   - `2:10`: `/incidents` → scrub Recharts replay timeline → click Propose Rollback.
   - `2:35`: `/experiments` → show 80% allocation bug & sensitive traits → `/access` (honest OSS limit).
