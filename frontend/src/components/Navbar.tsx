import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import {
  Shield,
  Layers,
  GitBranch,
  Radio,
  FileCheck2,
  Cpu,
  Flame,
  Globe2,
  Users2,
  Target,
  FlaskConical,
  RefreshCw,
  LogOut,
  SlidersHorizontal,
  Compass,
  BookOpen,
  AlertTriangle,
  Search,
  Menu,
  X,
} from "lucide-react";

export type TabId =
  | "start"
  | "inventory"
  | "flow"
  | "attack"
  | "experiments"
  | "timeline"
  | "leaks"
  | "policies"
  | "ai"
  | "incidents"
  | "constellation"
  | "access"
  | "targeting"
  | "lab";

interface NavItem {
  id: TabId;
  label: string;
  desc: string;
  icon: any;
  flagKey?: string;
  previewBadge?: string;
}

interface NavGroup {
  id: string;
  label: string;
  icon: string;
  description: string;
  items: NavItem[];
}

interface NavbarProps {
  activeTab: TabId;
  onSelectTab: (tab: TabId) => void;
  user: { username: string; role: string } | null;
  onLogout: () => void;
  onOpenActionDrawer: () => void;
  onOpenGlossary: () => void;
  onOpenCommandPalette?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  onSelectTab,
  user,
  onLogout,
  onOpenActionDrawer,
  onOpenGlossary,
  onOpenCommandPalette,
}) => {
  const [syncing, setSyncing] = useState(false);
  const [selfFlags, setSelfFlags] = useState<Record<string, boolean>>({});
  const [selfFlagsMeta, setSelfFlagsMeta] = useState<{
    last_sync_at: string | null;
    stale: boolean;
    last_error: string | null;
  }>({ last_sync_at: null, stale: false, last_error: null });

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const loadSelfFlags = () => {
    api
      .getSelfFlagsWithMeta()
      .then((meta) => {
        setSelfFlags(meta.flags);
        setSelfFlagsMeta({
          last_sync_at: meta.last_sync_at,
          stale: meta.stale,
          last_error: meta.last_error,
        });
      })
      .catch((err) => {
        setSelfFlagsMeta((prev) => ({
          ...prev,
          stale: true,
          last_error: err?.message || "Self-flag sync failed",
        }));
      });
  };

  useEffect(() => {
    loadSelfFlags();
    const timer = setInterval(loadSelfFlags, 10000);
    return () => clearInterval(timer);
  }, []);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.syncCollector();
      loadSelfFlags();
      alert(`Flagsmith collector synced ${res.synced_flags} feature snapshots.`);
    } catch (err: any) {
      alert(`Collector sync failed: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  // 5 Canonical Mega-Menu Groups
  const groups: NavGroup[] = [
    {
      id: "observe",
      label: "Observe",
      icon: "magnifier",
      description: "State snapshots, cryptochain ledger and client exposure",
      items: [
        {
          id: "inventory",
          label: "Inventory",
          desc: "Complete flag catalog, blast radii and evidence dossiers",
          icon: SlidersHorizontal,
        },
        {
          id: "timeline",
          label: "Timeline",
          desc: "SHA-256 tamper-evident ledger event playback",
          icon: Layers,
        },
        {
          id: "leaks",
          label: "Leak Radar",
          desc: "Secret and PII exposure radar across client SDK bundles",
          icon: Radio,
          flagKey: "flagatlas_leak_radar",
        },
      ],
    },
    {
      id: "analyze",
      label: "Analyze",
      icon: "target",
      description: "Topological route graphs, attack surfaces and constellations",
      items: [
        {
          id: "flow",
          label: "Flow Routes",
          desc: "Live route flow, simulation and guarded endpoint gates",
          icon: GitBranch,
          flagKey: "flagatlas_flow_routes",
        },
        {
          id: "attack",
          label: "Attack Surface",
          desc: "Flags-to-files-to-endpoints misuse and bypass graph",
          icon: Shield,
          flagKey: "flagatlas_attack_graph",
        },
        {
          id: "constellation",
          label: "Constellation",
          desc: "Celestial 3D and 2D cluster map of flag dependencies",
          icon: Globe2,
          flagKey: "flagatlas_constellation_3d",
        },
        {
          id: "experiments",
          label: "Experiment Guard",
          desc: "Live A/B allocation and segment degradation detector",
          icon: FlaskConical,
          flagKey: "flagatlas_experiment_guard",
        },
        {
          id: "targeting",
          label: "Targeting",
          desc: "Audience segmentation and sensitive PII trait radar",
          icon: Target,
          flagKey: "flagatlas_targeting_check",
        },
        {
          id: "access",
          label: "Access Graph",
          desc: "User roles, tokens and honest OSS credential boundaries",
          icon: Users2,
          flagKey: "flagatlas_access_graph",
        },
      ],
    },
    {
      id: "defend",
      label: "Defend",
      icon: "shield",
      description: "Policy enforcement, incident correlation and atomic remediations",
      items: [
        {
          id: "policies",
          label: "Policy Board",
          desc: "Real-time violation rules and auto-revert execution",
          icon: FileCheck2,
          flagKey: "flagatlas_policy_engine",
        },
        {
          id: "incidents",
          label: "Incidents",
          desc: "Error burst correlation and suspect flag rollback proposals",
          icon: Flame,
          flagKey: "flagatlas_incidents",
        },
      ],
    },
    {
      id: "intelligence",
      label: "Intelligence",
      icon: "compass",
      description: "Local Ollama LLM copilot and interactive operator guides",
      items: [
        {
          id: "ai",
          label: "AI Copilot",
          desc: "Local Ollama agent with clickable code citations",
          icon: Cpu,
          flagKey: "flagatlas_ai_chat",
        },
        {
          id: "start",
          label: "Start Here",
          desc: "Cinematic 3D landing, posture strip and setup guide",
          icon: Compass,
        },
      ],
    },
    {
      id: "lab",
      label: "Lab",
      icon: "gear",
      description: "Component preview sandbox and migration gatekeeper",
      items: [
        {
          id: "lab",
          label: "Preview & Lab",
          desc: "Safe local component toggles and schema migration gatekeeper",
          icon: FlaskConical,
          flagKey: "flagatlas_sandbox_lab",
        },
      ],
    },
  ];

  const isItemEnabled = (item: { flagKey?: string }) => {
    if (!item.flagKey) return true;
    return selfFlags[item.flagKey] !== false;
  };

  // Close mobile menu on Escape
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const formattedTime = selfFlagsMeta.last_sync_at
    ? new Date(selfFlagsMeta.last_sync_at).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      })
    : "Active";

  // Ordered Static 2-Row Navigation Breakdown (7 items per row)
  const row1Tabs: NavItem[] = [
    { id: "start", label: "Start Here", desc: "System landing & posture overview", icon: Compass },
    { id: "inventory", label: "Inventory", desc: "Flag catalog & evidence dossiers", icon: SlidersHorizontal },
    { id: "timeline", label: "Timeline", desc: "Ledger playback & state audit", icon: Layers },
    { id: "leaks", label: "Leak Radar", desc: "PII & secret exposure radar", icon: Radio, flagKey: "flagatlas_leak_radar" },
    { id: "flow", label: "Flow Routes", desc: "Route topology & guarded gates", icon: GitBranch, flagKey: "flagatlas_flow_routes" },
    { id: "attack", label: "Attack Surface", desc: "Flag bypass and misuse paths", icon: Shield, flagKey: "flagatlas_attack_graph" },
    { id: "constellation", label: "Constellation", desc: "3D/2D celestial cluster map", icon: Globe2, flagKey: "flagatlas_constellation_3d" },
  ];

  const row2Tabs: NavItem[] = [
    { id: "experiments", label: "Experiment Guard", desc: "A/B allocation & degradation", icon: FlaskConical, flagKey: "flagatlas_experiment_guard" },
    { id: "targeting", label: "Targeting", desc: "Audience segmentation & traits", icon: Target, flagKey: "flagatlas_targeting_check" },
    { id: "access", label: "Access Graph", desc: "Roles, tokens & OSS credentials", icon: Users2, flagKey: "flagatlas_access_graph" },
    { id: "policies", label: "Policy Board", desc: "Rules & auto-revert execution", icon: FileCheck2, flagKey: "flagatlas_policy_engine" },
    { id: "incidents", label: "Incidents", desc: "Error correlation & rollback proposals", icon: Flame, flagKey: "flagatlas_incidents" },
    { id: "ai", label: "AI Copilot", desc: "Local Ollama agent with citations", icon: Cpu, flagKey: "flagatlas_ai_chat" },
    { id: "lab", label: "Preview & Lab", desc: "Sandbox toggles & schema gates", icon: FlaskConical, flagKey: "flagatlas_sandbox_lab" },
  ];

  return (
    <header className="sticky top-0 z-40 bg-[#0B0D14]/95 border-b border-white/8 w-full select-none" role="banner">
      {/* Top Main Navigation Bar */}
      <div className="w-full max-w-[1920px] mx-auto px-3 sm:px-4 lg:px-6 h-16 flex items-center justify-between gap-3 min-w-0">
        {/* Brand Block */}
        <div
          onClick={() => onSelectTab("start")}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              onSelectTab("start");
            }
          }}
          tabIndex={0}
          role="button"
          aria-label="FlagAtlas Home"
          className="flex items-center gap-2.5 cursor-pointer group shrink-0 min-w-0 rounded-lg focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none py-1"
        >
          <div className="relative w-9 h-9 rounded-lg bg-white/95 border border-white/15 group-hover:border-[#2DD4BF]/60 transition-colors shrink-0 flex items-center justify-center p-0.5 overflow-hidden">
            <img
              src="/flagatlas-icon.png"
              alt=""
              aria-hidden="true"
              className="w-full h-full object-contain"
            />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 whitespace-nowrap">
              <span className="text-base font-serif font-medium tracking-tight text-[#EEF0F5]">
                FlagAtlas
              </span>
              <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-white/6 text-[#A3A9B8] border border-white/10 shrink-0">
                v6
              </span>
            </div>
            <p className="text-[11px] font-mono text-[#7A8296] whitespace-nowrap hidden sm:block truncate">
              Control plane
            </p>
          </div>
        </div>

        {/* Center Search Field Trigger */}
        {onOpenCommandPalette && (
          <div className="flex-1 max-w-[420px] hidden md:flex items-center min-w-[200px] mx-4">
            <button
              type="button"
              onClick={onOpenCommandPalette}
              title="Search flags, routes, policies (Ctrl+K)"
              aria-label="Search flags and routes (Ctrl+K)"
              className="w-full flex items-center justify-between gap-3 px-3.5 py-2 rounded-lg bg-[#11141C] border border-white/10 hover:border-white/20 text-[#A3A9B8] hover:text-[#EEF0F5] text-xs font-mono transition-colors focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none group"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <Search className="w-4 h-4 text-[#7A8296] group-hover:text-[#2DD4BF] transition-colors shrink-0" />
                <span className="truncate">Search flags, routes, policies</span>
              </div>
              <kbd className="px-1.5 py-0.5 rounded bg-[#181C26] text-[11px] text-[#A3A9B8] border border-white/10 shrink-0 font-mono">
                Ctrl+K
              </kbd>
            </button>
          </div>
        )}

        {/* Status Cluster + Actions + Profile */}
        <div className="flex items-center gap-2 shrink-0">
          {onOpenCommandPalette && (
            <button
              type="button"
              onClick={onOpenCommandPalette}
              title="Search atlas (Ctrl+K)"
              aria-label="Search atlas (Ctrl+K)"
              className="flex md:hidden p-2 rounded-lg bg-[#11141C] border border-white/10 hover:border-white/20 text-[#A3A9B8] hover:text-[#EEF0F5] shrink-0 transition-colors focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none"
            >
              <Search className="w-4 h-4" />
            </button>
          )}

          {/* Status Cluster */}
          <div className="hidden lg:flex items-center gap-1.5 text-[11px] font-mono shrink-0">
            <span
              title="Connected to Flagsmith OSS Backend"
              className="px-2.5 py-1 rounded-md bg-[#11141C] border border-white/8 text-[#A3A9B8] flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-[#4CC38A] shrink-0" />
              <span>Flagsmith</span>
            </span>

            <span
              title="Cryptographic SHA-256 Ledger Chain Valid"
              className="px-2.5 py-1 rounded-md bg-[#11141C] border border-white/8 text-[#A3A9B8] flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-[#2DD4BF] shrink-0" />
              <span>Ledger Valid</span>
            </span>

            {selfFlagsMeta.stale ? (
              <span
                title={selfFlagsMeta.last_error || "Self-flag sync is stale"}
                className="px-2.5 py-1 rounded-md bg-[#1A150B] border border-[#E5A03D]/30 text-[#FBBF24] flex items-center gap-1.5 whitespace-nowrap shrink-0"
              >
                <AlertTriangle className="w-3.5 h-3.5 text-[#E5A03D] shrink-0" />
                <span>Self-Flags Stale</span>
              </span>
            ) : (
              <span
                title={`Flagsmith Self-Flags Active (Last Sync: ${formattedTime})`}
                className="px-2.5 py-1 rounded-md bg-[#11141C] border border-white/8 text-[#A3A9B8] flex items-center gap-1.5 whitespace-nowrap shrink-0"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-[#4CC38A] shrink-0" />
                <span>Self-Flags:</span>
                <span className="text-[#4CC38A] font-medium">{formattedTime}</span>
              </span>
            )}
          </div>

          {/* Action Service Hero Button */}
          <button
            type="button"
            id="btn-action-service"
            onClick={onOpenActionDrawer}
            className="btn-3d-action px-3.5 py-1.5 text-xs font-semibold rounded-lg flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0 focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none"
          >
            <Shield className="w-3.5 h-3.5 shrink-0" />
            <span>Action Service</span>
          </button>

          {/* Sync Trigger Button */}
          <button
            type="button"
            onClick={handleSync}
            disabled={syncing}
            title="Poll Flagsmith API for latest flag snapshots"
            aria-label="Poll Flagsmith API for latest flag snapshots"
            className="p-2 rounded-lg bg-[#11141C] hover:bg-[#181C26] border border-white/10 hover:border-white/20 text-[#A3A9B8] hover:text-[#EEF0F5] transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none"
          >
            <RefreshCw className={`w-3.5 h-3.5 shrink-0 ${syncing ? "animate-spin text-[#2DD4BF]" : ""}`} />
          </button>

          {/* Glossary / Docs Button */}
          <button
            type="button"
            onClick={onOpenGlossary}
            title="Open Flagsmith & FlagAtlas Glossary"
            aria-label="Open Flagsmith & FlagAtlas Glossary"
            className="p-2 rounded-lg bg-[#11141C] hover:bg-[#181C26] border border-white/10 hover:border-white/20 text-[#A3A9B8] hover:text-[#EEF0F5] transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none hidden sm:block"
          >
            <BookOpen className="w-3.5 h-3.5 shrink-0" />
          </button>

          {/* User Profile & Logout */}
          {user && (
            <div className="flex items-center gap-1.5 pl-2 border-l border-white/10 shrink-0">
              <span className="text-xs font-mono text-[#A3A9B8] px-2 py-1 rounded-md bg-[#11141C] border border-white/8 whitespace-nowrap truncate max-w-[80px] sm:max-w-[120px]">
                {user.username}
              </span>
              <button
                type="button"
                onClick={onLogout}
                title="Logout"
                aria-label="Logout"
                className="p-1.5 rounded-lg hover:bg-[#E5484D]/10 text-[#7A8296] hover:text-[#F87171] transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-[#E5484D] focus-visible:outline-none"
              >
                <LogOut className="w-4 h-4 shrink-0" />
              </button>
            </div>
          )}

          {/* Mobile Hamburger Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-lg bg-[#11141C] 2xl:hidden text-[#A3A9B8] border border-white/10 shrink-0 focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none"
            aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Static 2-Row Navigation Strip */}
      <div className="border-t border-white/8 bg-[#0B0D14] w-full py-1.5 px-3 sm:px-4 lg:px-6">
        <div className="w-full max-w-[1920px] mx-auto space-y-1">
          {/* Row 1: Observability & Topology (7 Items) */}
          <div
            className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-1 w-full"
            role="tablist"
            aria-label="Observability and Topology Tabs"
          >
            {row1Tabs.filter(isItemEnabled).map((item) => {
              const ItemIcon = item.icon;
              const isActive = activeTab === item.id;

              return (
                <button
                  key={item.id}
                  role="tab"
                  aria-selected={isActive}
                  id={`nav-tab-${item.id}`}
                  onClick={() => onSelectTab(item.id)}
                  title={item.desc}
                  className={`flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-lg text-xs font-mono whitespace-nowrap transition-colors focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none ${
                    isActive
                      ? "tab-3d-active text-[#EEF0F5] font-medium"
                      : "bg-[#11141C] text-[#A3A9B8] hover:text-[#EEF0F5] hover:bg-[#181C26] border border-white/6 hover:border-white/15"
                  }`}
                >
                  <ItemIcon
                    className={`w-3.5 h-3.5 shrink-0 ${
                      isActive ? "text-[#2DD4BF]" : "text-[#7A8296]"
                    }`}
                  />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>

          {/* Row 2: Governance, Guardrails & Intelligence (7 Items) */}
          <div
            className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-1 w-full"
            role="tablist"
            aria-label="Governance and Guardrail Tabs"
          >
            {row2Tabs.filter(isItemEnabled).map((item) => {
              const ItemIcon = item.icon;
              const isActive = activeTab === item.id;

              return (
                <button
                  key={item.id}
                  role="tab"
                  aria-selected={isActive}
                  id={`nav-tab-${item.id}`}
                  onClick={() => onSelectTab(item.id)}
                  title={item.desc}
                  className={`flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-lg text-xs font-mono whitespace-nowrap transition-colors focus-visible:ring-2 focus-visible:ring-[#2DD4BF] focus-visible:outline-none ${
                    isActive
                      ? "tab-3d-active text-[#EEF0F5] font-medium"
                      : "bg-[#11141C] text-[#A3A9B8] hover:text-[#EEF0F5] hover:bg-[#181C26] border border-white/6 hover:border-white/15"
                  }`}
                >
                  <ItemIcon
                    className={`w-3.5 h-3.5 shrink-0 ${
                      isActive ? "text-[#2DD4BF]" : "text-[#7A8296]"
                    }`}
                  />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Accessible Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile Navigation Drawer"
          className="fixed inset-0 top-16 bg-[#0B0D14]/98 z-50 p-4 sm:p-6 overflow-y-auto 2xl:hidden"
        >
          {/* Mobile Quick Status Header */}
          <div className="mb-6 p-3 rounded-xl bg-[#11141C] border border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
            <div className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-[#4CC38A]" />
              <span className="text-[#A3A9B8]">Flagsmith Connected</span>
            </div>
            <div className="flex items-center gap-2 text-[#A3A9B8]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#2DD4BF]" />
              <span>Ledger Valid</span>
            </div>
            <div className="text-[#4CC38A] font-medium">
              Self-Flags: {formattedTime}
            </div>
          </div>

          <div className="space-y-6">
            {groups.map((group) => (
              <div key={group.id} className="space-y-2">
                <div className="text-xs font-mono text-[#A3A9B8] font-medium">
                  {group.label}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {group.items.filter(isItemEnabled).map((item) => {
                    const ItemIcon = item.icon;
                    const isCurrent = activeTab === item.id;

                    return (
                      <button
                        key={item.id}
                        onClick={() => {
                          onSelectTab(item.id);
                          setMobileMenuOpen(false);
                        }}
                        className={`flex items-center gap-3 p-3 rounded-xl border text-left transition-colors ${
                          isCurrent
                            ? "bg-[#181C26] text-[#EEF0F5] border-[#2DD4BF]/40"
                            : "bg-[#11141C] text-[#A3A9B8] border-white/8 hover:border-white/15 hover:bg-[#151923]"
                        }`}
                      >
                        <div className={`p-2 rounded-lg shrink-0 ${isCurrent ? "bg-[#2DD4BF]/15 text-[#2DD4BF]" : "bg-white/5 text-[#7A8296]"}`}>
                          <ItemIcon className="w-4 h-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="text-sm font-medium text-[#EEF0F5] truncate">{item.label}</div>
                          <div className="text-xs text-[#7A8296] truncate mt-0.5">{item.desc}</div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </header>
  );
};
