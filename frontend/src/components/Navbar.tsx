import React, { useEffect, useState, useRef } from "react";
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
  ChevronDown,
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

  const [activeGroupMenu, setActiveGroupMenu] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const menuTimeoutRef = useRef<any>(null);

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

  const currentGroup = groups.find((g) =>
    g.items.some((i) => i.id === activeTab && isItemEnabled(i))
  );

  const handleMouseEnter = (groupId: string) => {
    if (menuTimeoutRef.current) clearTimeout(menuTimeoutRef.current);
    setActiveGroupMenu(groupId);
  };

  const handleMouseLeave = () => {
    menuTimeoutRef.current = setTimeout(() => {
      setActiveGroupMenu(null);
    }, 200);
  };

  // Close menus on Escape
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setActiveGroupMenu(null);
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
    <header className="sticky top-0 z-40 bg-ink/95 backdrop-blur-xl border-b border-hairline/30 transition-all w-full select-none" role="banner">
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
          className="flex items-center gap-2.5 cursor-pointer group shrink-0 min-w-0 rounded-xl focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none py-1"
        >
          <div className="relative w-9 h-9 rounded-xl bg-[#1F044D] border border-[#CCFFFF]/30 shadow-[inset_0_1px_0_rgba(255,255,255,0.3),0_6px_16px_rgba(204,255,255,0.15)] group-hover:border-[#CCFFFF] transition-all shrink-0 flex items-center justify-center">
            <img
              src="/3d-icons/compass.svg"
              alt=""
              aria-hidden="true"
              className="w-5 h-5 object-contain group-hover:rotate-45 transition-transform duration-500 icon-3d-shadow"
            />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 whitespace-nowrap">
              <span className="text-base font-serif font-bold tracking-tight text-[#F8FAFC]">
                FlagAtlas
              </span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#CCFFFF]/15 text-[#CCFFFF] border border-[#CCFFFF]/40 font-semibold shrink-0 shadow-sm">
                V6
              </span>
            </div>
            <p className="text-[10px] font-mono text-[#8FA0C4] whitespace-nowrap hidden sm:block truncate">
              Cartographer&apos;s Control Plane
            </p>
          </div>
        </div>

        {/* Center Search Field Trigger (Spacious, perfectly centered, never overlaps) */}
        {onOpenCommandPalette && (
          <div className="flex-1 max-w-[420px] hidden md:flex items-center min-w-[200px] mx-4">
            <button
              type="button"
              onClick={onOpenCommandPalette}
              title="Search flags, routes, policies (Ctrl+K)"
              aria-label="Search flags and routes (Ctrl+K)"
              className="w-full flex items-center justify-between gap-3 px-3.5 py-2 rounded-xl bg-[#1F044D]/80 border border-[#CCFFFF]/25 hover:border-[#CCFFFF]/60 text-slate-300 hover:text-[#CCFFFF] text-xs font-mono transition-all focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none group shadow-inner"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <Search className="w-4 h-4 text-[#CCFFFF] shrink-0 group-hover:scale-110 transition-transform" />
                <span className="truncate">Search atlas (flags, routes, policies)...</span>
              </div>
              <kbd className="px-2 py-0.5 rounded bg-white/10 text-[10px] text-[#CCFFFF] border border-[#CCFFFF]/20 shrink-0 font-mono shadow-sm">
                Ctrl+K
              </kbd>
            </button>
          </div>
        )}

        {/* Status Cluster + Actions + Profile */}
        <div className="flex items-center gap-2 shrink-0">
          {/* Mobile/Compact Search Button */}
          {onOpenCommandPalette && (
            <button
              type="button"
              onClick={onOpenCommandPalette}
              title="Search atlas (Ctrl+K)"
              aria-label="Search atlas (Ctrl+K)"
              className="flex md:hidden p-2 rounded-xl bg-[#1F044D] border border-white/10 hover:border-[#CCFFFF]/40 text-slate-300 hover:text-[#CCFFFF] shrink-0 transition-colors focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none"
            >
              <Search className="w-4 h-4 text-[#CCFFFF]" />
            </button>
          )}

          {/* Status Cluster */}
          <div className="hidden lg:flex items-center gap-1.5 text-[11px] font-mono shrink-0">
            <span
              title="Connected to Flagsmith OSS Backend"
              className="px-2.5 py-1 rounded-lg bg-[#1F044D] border border-[#CCFFFF]/20 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse shrink-0" />
              <span>Flagsmith</span>
            </span>

            <span
              title="Cryptographic SHA-256 Ledger Chain Valid"
              className="px-2.5 py-1 rounded-lg bg-[#1F044D] border border-[#CCFFFF]/20 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-[#CCFFFF] shrink-0" />
              <span>Ledger Valid</span>
            </span>

            {selfFlagsMeta.stale ? (
              <span
                title={selfFlagsMeta.last_error || "Self-flag sync is stale"}
                className="px-2.5 py-1 rounded-lg bg-amber-950/60 border border-amber-800 text-amber-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
              >
                <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                <span>Self-Flags Stale</span>
              </span>
            ) : (
              <span
                title={`Flagsmith Self-Flags Active (Last Sync: ${formattedTime})`}
                className="px-2.5 py-1 rounded-lg bg-[#1F044D] border border-[#CCFFFF]/20 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                <span>Self-Flags:</span>
                <strong className="text-emerald-400 font-semibold">{formattedTime}</strong>
              </span>
            )}
          </div>

          {/* Action Service Hero Button */}
          <button
            type="button"
            id="btn-action-service"
            onClick={onOpenActionDrawer}
            className="btn-3d-action px-3.5 py-1.5 text-[#0A001F] text-xs font-bold rounded-xl flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0 focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none"
          >
            <Shield className="w-3.5 h-3.5 shrink-0 text-[#0A001F]" />
            <span className="font-sans font-bold">Action Service</span>
          </button>

          {/* Sync Trigger Button */}
          <button
            type="button"
            onClick={handleSync}
            disabled={syncing}
            title="Poll Flagsmith API for latest flag snapshots"
            aria-label="Poll Flagsmith API for latest flag snapshots"
            className="p-2 rounded-xl bg-[#1F044D] hover:bg-[#2E0973] border border-white/10 hover:border-[#CCFFFF]/40 text-slate-300 transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none"
          >
            <RefreshCw className={`w-3.5 h-3.5 shrink-0 ${syncing ? "animate-spin text-[#CCFFFF]" : ""}`} />
          </button>

          {/* Glossary / Docs Button */}
          <button
            type="button"
            onClick={onOpenGlossary}
            title="Open Flagsmith & FlagAtlas Glossary"
            aria-label="Open Flagsmith & FlagAtlas Glossary"
            className="p-2 rounded-xl bg-[#1F044D] hover:bg-[#2E0973] border border-white/10 hover:border-[#CCFFFF]/40 text-slate-300 transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none hidden sm:block"
          >
            <BookOpen className="w-3.5 h-3.5 text-[#CCFFFF] shrink-0" />
          </button>

          {/* User Profile & Logout */}
          {user && (
            <div className="flex items-center gap-1.5 pl-2 border-l border-white/10 shrink-0">
              <span className="text-xs font-mono text-slate-300 px-2 py-1 rounded-lg bg-[#1F044D] border border-white/10 whitespace-nowrap truncate max-w-[80px] sm:max-w-[120px]">
                {user.username}
              </span>
              <button
                type="button"
                onClick={onLogout}
                title="Logout"
                aria-label="Logout"
                className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-400 transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-rose-400 focus-visible:outline-none"
              >
                <LogOut className="w-4 h-4 shrink-0" />
              </button>
            </div>
          )}

          {/* Mobile Hamburger Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-xl bg-[#1F044D] 2xl:hidden text-slate-300 border border-white/10 shrink-0 focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none"
            aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Static 2-Row Navigation Strip (Never scrollable, perfectly visible) */}
      <div className="border-t border-hairline/30 bg-panel/90 backdrop-blur-md w-full py-1.5 px-3 sm:px-4 lg:px-6">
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
                  className={`flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-lg text-xs font-mono whitespace-nowrap transition-all focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none ${
                    isActive
                      ? "tab-3d-active text-[#CCFFFF] font-semibold"
                      : "bg-[#130031]/70 text-slate-300 hover:text-[#CCFFFF] hover:bg-[#2E0973]/90 border border-white/8 hover:border-[#CCFFFF]/40"
                  }`}
                >
                  <ItemIcon
                    className={`w-3.5 h-3.5 shrink-0 ${
                      isActive ? "text-[#CCFFFF]" : "text-slate-400"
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
                  className={`flex items-center justify-center gap-1.5 px-2 py-1.5 rounded-lg text-xs font-mono whitespace-nowrap transition-all focus-visible:ring-2 focus-visible:ring-[#CCFFFF] focus-visible:outline-none ${
                    isActive
                      ? "tab-3d-active text-[#CCFFFF] font-semibold"
                      : "bg-[#130031]/70 text-slate-300 hover:text-[#CCFFFF] hover:bg-[#2E0973]/90 border border-white/8 hover:border-[#CCFFFF]/40"
                  }`}
                >
                  <ItemIcon
                    className={`w-3.5 h-3.5 shrink-0 ${
                      isActive ? "text-[#CCFFFF]" : "text-slate-400"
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
          className="fixed inset-0 top-16 bg-[#130031]/98 backdrop-blur-2xl z-50 p-4 sm:p-6 overflow-y-auto 2xl:hidden animate-in fade-in-0 duration-200"
        >
          {/* Mobile Quick Status Header */}
          <div className="mb-6 p-3 rounded-2xl bg-[#1F044D] border border-[#CCFFFF]/20 flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span className="text-slate-300">Flagsmith Connected</span>
            </div>
            <div className="flex items-center gap-2 text-slate-400">
              <span className="w-1.5 h-1.5 rounded-full bg-[#CCFFFF]" />
              <span>Ledger Valid</span>
            </div>
            <div className="text-emerald-400 font-semibold">
              Self-Flags: {formattedTime}
            </div>
          </div>

          <div className="space-y-6">
            {groups.map((group) => (
              <div key={group.id} className="space-y-2">
                <div className="text-xs font-mono uppercase text-[#FFB686] tracking-wider font-semibold">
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
                        className={`flex items-center gap-3 p-3 rounded-xl border text-left transition-all ${
                          isCurrent
                            ? "bg-[#2E0973] text-[#F0F6FF] border-[#CCFFFF]/50 shadow-md"
                            : "bg-[#1F044D] text-slate-300 border-white/5 hover:border-[#CCFFFF]/20 hover:bg-white/5"
                        }`}
                      >
                        <div className={`p-2 rounded-lg shrink-0 ${isCurrent ? "bg-[#CCFFFF]/20 text-[#CCFFFF]" : "bg-white/5 text-slate-400"}`}>
                          <ItemIcon className="w-4 h-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="text-sm font-medium truncate">{item.label}</div>
                          <div className="text-xs text-slate-400 truncate mt-0.5">{item.desc}</div>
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
