// DemoShop client-side Flagsmith helper (Tree-sitter scannable literal flag calls)
(function () {
  const state = { flags: {} };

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

  async function initClientFlags() {
    try {
      const resp = await fetch("/api/flags/client");
      if (!resp.ok) return;
      const data = await resp.json();
      state.flags = data.flags || {};

      if (flagClient.hasFeature("dark_mode_ui")) {
        document.body.classList.add("theme-dark");
      } else {
        document.body.classList.remove("theme-dark");
      }

      const adminLink = document.getElementById("nav-admin-link");
      if (adminLink) {
        if (flagClient.hasFeature("admin_panel_ui")) {
          adminLink.classList.remove("hidden");
        } else {
          adminLink.classList.add("hidden");
        }
      }

      const bannerEl = document.getElementById("experiment-banner-variant");
      if (bannerEl) {
        const variant = flagClient.getValue("checkout_banner_experiment", "control_banner");
        bannerEl.textContent = String(variant);
      }
    } catch (_err) {
      // Non-fatal in offline/unit mode
    }
  }

  document.addEventListener("DOMContentLoaded", initClientFlags);
})();
