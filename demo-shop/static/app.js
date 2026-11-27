// DemoShop client-side Flagsmith helper + 2-second live polling + Flagsmith Inspector
(function () {
  const state = {
    flags: {},
    inspector: null,
    snapshotMap: null,
    showCode: false,
  };

  const flagClient = {
    hasFeature(name) {
      return Boolean(state.flags[name] && state.flags[name].enabled);
    },
    getValue(name, fallback = null) {
      if (!state.flags[name]) return fallback;
      const v = state.flags[name].feature_state_value;
      return v === null || v === undefined ? fallback : v;
    },
  };

  window.demoShopFlagClient = flagClient;

  function showToast(message) {
    let stack = document.getElementById("toast-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "toast-stack";
      stack.className = "toast-stack";
      document.body.appendChild(stack);
    }
    const toast = document.createElement("div");
    toast.className = "toast-item";
    toast.textContent = message;
    stack.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4500);
  }

  function applyLiveDomUpdates(inspectorData) {
    if (!inspectorData || !Array.isArray(inspectorData.flags)) return;
    const byName = {};
    for (const item of inspectorData.flags) {
      byName[item.name] = item;
    }

    // Dark mode live flip
    if (byName.dark_mode_ui && byName.dark_mode_ui.enabled) {
      document.body.classList.add("theme-dark");
    } else if (byName.dark_mode_ui) {
      document.body.classList.remove("theme-dark");
    }

    // Admin link live flip
    const adminLink = document.getElementById("nav-admin-link");
    if (adminLink && byName.admin_panel_ui) {
      adminLink.classList.toggle("hidden", !byName.admin_panel_ui.enabled);
    }

    // Banner variant live update
    const bannerEl = document.getElementById("experiment-banner-variant");
    if (bannerEl && byName.checkout_banner_experiment) {
      bannerEl.textContent = String(byName.checkout_banner_experiment.value ?? "control_banner");
    }

    // Store status live numbers
    const rpmEl = document.getElementById("live-rate-limit-rpm");
    if (rpmEl && byName.rate_limit_rpm) {
      rpmEl.textContent = String(byName.rate_limit_rpm.value ?? "60");
    }
    const fraudEl = document.getElementById("live-fraud-threshold");
    if (fraudEl && byName.fraud_scoring_strict) {
      fraudEl.textContent = String(byName.fraud_scoring_strict.value ?? "0.75");
    }

    // Debug HUD live toggle
    const hud = document.getElementById("debug-hud-overlay");
    if (hud && byName.debug_mode) {
      hud.classList.toggle("hidden", !byName.debug_mode.enabled);
    }

    // Payment unprotected ribbon live toggle
    const payRibbon = document.getElementById("payment-unprotected-ribbon");
    if (payRibbon && byName.payment_auth_required) {
      payRibbon.classList.toggle("hidden", Boolean(byName.payment_auth_required.enabled));
    }
  }

  function renderInspector(data) {
    const body = document.getElementById("inspector-body");
    const meta = document.getElementById("inspector-meta");
    if (!body || !data) return;

    if (meta) {
      const traitsStr = JSON.stringify(data.identity?.traits || {});
      meta.innerHTML =
        `<div><strong>Identity:</strong> <code>${escapeHtml(data.identity?.identifier || "anonymous")}</code></div>` +
        `<div><strong>Traits:</strong> <code>${escapeHtml(traitsStr)}</code></div>` +
        `<div><strong>Client SDK:</strong> ${escapeHtml(data.client_sdk_mode || "")}</div>` +
        `<div><strong>Server SDK:</strong> ${escapeHtml(data.server_sdk_mode || "")}</div>` +
        `<div><strong>Last Evaluated:</strong> ${escapeHtml(data.evaluated_at || "")}</div>`;
    }

    const rows = (data.flags || []).map((f) => {
      const badge = f.enabled
        ? '<span class="badge badge-ok">ON</span>'
        : '<span class="badge badge-danger">OFF</span>';
      const valStr = f.value === null || f.value === undefined ? "null" : String(f.value);
      const maskedVal = valStr.length > 36 ? valStr.slice(0, 24) + "..." : valStr;
      const codeHtml = state.showCode
        ? `<div style="margin-top:4px;"><code style="font-size:10px;display:block;word-break:break-all;">${escapeHtml(f.code_snippet || "")}</code></div>`
        : "";
      return `<tr>
        <td>
          <strong><code>${escapeHtml(f.name)}</code></strong>
          <div><a href="${escapeHtml(f.deep_link || "#")}" target="_blank" rel="noopener" style="font-size:10px;color:var(--accent);">Open in Flagsmith &rarr;</a></div>
          ${codeHtml}
        </td>
        <td>${badge}</td>
        <td><code>${escapeHtml(maskedVal)}</code></td>
        <td>${escapeHtml(f.reason || "Environment Default")}</td>
        <td>${escapeHtml(f.sdk_mode || "")}</td>
      </tr>`;
    });

    body.innerHTML = `<table class="inspector-table">
      <thead><tr><th>Flag</th><th>State</th><th>Value</th><th>Why</th><th>SDK Mode</th></tr></thead>
      <tbody>${rows.join("")}</tbody>
    </table>`;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function pollInspector(isInitial) {
    try {
      const resp = await fetch("/api/flags/inspector", { cache: "no-store" });
      if (!resp.ok) return;
      const data = await resp.json();
      state.inspector = data;

      // Sync flagClient map (client-visible view)
      const clientResp = await fetch("/api/flags/client", { cache: "no-store" });
      if (clientResp.ok) {
        const cData = await clientResp.json();
        state.flags = cData.flags || {};
      }

      // Detect flag changes since last poll
      const nextMap = {};
      for (const f of data.flags || []) {
        nextMap[f.name] = `${f.enabled}:${String(f.value)}`;
      }
      if (state.snapshotMap && !isInitial) {
        let anyChanged = false;
        for (const f of data.flags || []) {
          const prev = state.snapshotMap[f.name];
          const curr = nextMap[f.name];
          if (prev !== undefined && prev !== curr) {
            anyChanged = true;
            showToast(`Flag changed: ${f.name} -> ${f.enabled ? "ON" : "OFF"} (${f.value ?? ""})`);
          }
        }
        if (anyChanged) {
          applyLiveDomUpdates(data);
        }
      }
      state.snapshotMap = nextMap;
      renderInspector(data);
    } catch (_err) {
      // Non-fatal in offline/unit mode
    }
  }

  window.toggleFlagsmithInspector = function () {
    const drawer = document.getElementById("flagsmith-inspector-drawer");
    if (!drawer) return;
    drawer.classList.toggle("hidden");
    try {
      localStorage.setItem("demoshop_inspector_open", drawer.classList.contains("hidden") ? "0" : "1");
    } catch (_) {}
  };

  window.toggleInspectorCode = function () {
    state.showCode = !state.showCode;
    const btn = document.getElementById("inspector-code-btn");
    if (btn) btn.textContent = state.showCode ? "Hide SDK code" : "Show me the code";
    if (state.inspector) renderInspector(state.inspector);
  };

  document.addEventListener("DOMContentLoaded", function () {
    // Restore inspector open preference if desired
    try {
      if (localStorage.getItem("demoshop_inspector_open") === "1") {
        const drawer = document.getElementById("flagsmith-inspector-drawer");
        if (drawer) drawer.classList.remove("hidden");
      }
    } catch (_) {}

    pollInspector(true);
    setInterval(() => pollInspector(false), 2000);
  });
})();
