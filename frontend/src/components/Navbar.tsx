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
  Sparkles,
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

interface NavGroup {
  id: string;
  label: string;
  icon: string; // 3D icon
  description: string;
  items: {
    id: TabId;
    label: string;
    desc: string;
    icon: any;
    flagKey?: string;
    previewBadge?: string;
  }[];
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

  // 5 Canonical Mega-Menu Groups as defined in V6 Master Prompt
  const groups: NavGroup[] = [
    {
      id: "observe",
      label: "Observe",
      icon: "magnifier",
      description: "State snapshots, cryptochain ledger & client exposure",
      items: [
        {
          id: "inventory",
          label: "Inventory",
          desc: "Complete flag catalog, blast radii & evidence dossiers",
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
          desc: "Secret & PII exposure radar across client SDK bundles",
          icon: Radio,
          flagKey: "flagatlas_leak_radar",
        },
      ],
    },
    {
      id: "analyze",
      label: "Analyze",
      icon: "target",
      description: "Topological route graphs, attack surfaces & constellations",
      items: [
        {
          id: "flow",
          label: "Flow Routes",
          desc: "Live route flow, simulation & guarded endpoint gates",
          icon: GitBranch,
          flagKey: "flagatlas_flow_routes",
        },
        {
          id: "attack",
          label: "Attack Surface",
          desc: "Flags-to-files-to-endpoints misuse & bypass graph",
          icon: Shield,
          flagKey: "flagatlas_attack_graph",
        },
        {
          id: "constellation",
          label: "Constellation",
          desc: "Celestial 3D & 2D cluster map of flag dependencies",
          icon: Globe2,
          flagKey: "flagatlas_constellation_3d",
        },
        {
          id: "experiments",
          label: "Experiment Guard",
          desc: "Live A/B allocation & segment degradation detector",
          icon: FlaskConical,
          flagKey: "flagatlas_experiment_guard",
        },
        {
          id: "targeting",
          label: "Targeting",
          desc: "Audience segmentation & sensitive PII trait radar",
          icon: Target,
          flagKey: "flagatlas_targeting_check",
        },
        {
          id: "access",
          label: "Access Graph",
          desc: "User roles, tokens & honest OSS credential boundaries",
          icon: Users2,
          flagKey: "flagatlas_access_graph",
        },
      ],
    },
    {
      id: "defend",
      label: "Defend",
      icon: "shield",
      description: "Policy enforcement, incident correlation & atomic remediations",
      items: [
        {
          id: "policies",
          label: "Policy Board",
          desc: "Real-time violation rules & auto-revert execution",
          icon: FileCheck2,
          flagKey: "flagatlas_policy_engine",
        },
        {
          id: "incidents",
          label: "Incidents",
          desc: "Error burst correlation & suspect flag rollback proposals",
          icon: Flame,
          flagKey: "flagatlas_incidents",
        },
      ],
    },
    {
      id: "intelligence",
      label: "Intelligence",
      icon: "compass",
      description: "Local Ollama LLM copilot & interactive operator guides",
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
          desc: "Cinematic 3D landing, posture strip & setup guide",
          icon: Compass,
        },
      ],
    },
    {
      id: "lab",
      label: "Lab",
      icon: "gear",
      description: "Component preview sandbox & migration gatekeeper",
      items: [
        {
          id: "lab",
          label: "Preview & Lab",
          desc: "Safe local component toggles & schema migration gatekeeper",
          icon: FlaskConical,
          flagKey: "flagatlas_sandbox_lab",
        },
      ],
    },
  ];

  // Helper to test if item is allowed by self-flags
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

  return (
    <header className="sticky top-0 z-40 bg-[#06080F]/90 backdrop-blur-xl border-b border-white/8 transition-all">
      {/* Top Main Navigation Bar */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        {/* Brand */}
        <div
          onClick={() => onSelectTab("start")}
          className="flex items-center space-x-3 cursor-pointer group select-none"
        >
          <div className="relative w-9 h-9 rounded-xl bg-gradient-to-tr from-cyan-500 via-indigo-600 to-amber-500 p-[1px] shadow-lg shadow-cyan-950/50 group-hover:shadow-cyan-500/20 transition-all">
            <div className="w-full h-full bg-[#0B1020] rounded-[11px] flex items-center justify-center">
              <img
                src="/3d-icons/compass.svg"
                alt="FlagAtlas Logo"
                className="w-5 h-5 object-contain group-hover:rotate-45 transition-transform duration-500"
              />
            </div>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-base font-serif font-bold tracking-tight text-[#EAF0FF]">
                FlagAtlas
              </span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 text-[#E8B04B] border border-amber-500/20">
                V6
              </span>
            </div>
            <p className="text-[10px] font-mono text-[#8FA0C4] hidden sm:block">
              Cartographer&apos;s Control Plane
            </p>
          </div>
        </div>

        {/* Grouped Mega-Menu Trigger Buttons (Desktop) */}
        <nav className="hidden lg:flex items-center space-x-1 relative" aria-label="Main Navigation">
          {groups.map((group) => {
            const isGroupActive = currentGroup?.id === group.id;
            const isOpen = activeGroupMenu === group.id;

            return (
              <div
                key={group.id}
                onMouseEnter={() => handleMouseEnter(group.id)}
                onMouseLeave={handleMouseLeave}
                className="relative"
              >
                <button
                  type="button"
                  onClick={() => {
                    const firstValid = group.items.find(isItemEnabled);
                    if (firstValid) onSelectTab(firstValid.id);
                  }}
                  className={`flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-mono transition-all ${
                    isGroupActive
                      ? "text-[#E8B04B] bg-[#111833]/80 border border-amber-500/20"
                      : "text-slate-300 hover:text-white hover:bg-white/5 border border-transparent"
                  }`}
                  aria-expanded={isOpen}
                >
                  <span>{group.label}</span>
                  <ChevronDown
                    className={`w-3.5 h-3.5 text-slate-400 transition-transform duration-200 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {/* Mega-Menu Panel */}
                {isOpen && (
                  <div
                    className="absolute top-full left-0 mt-2 w-80 glass-panel-elevated p-3 rounded-2xl border border-white/10 shadow-2xl z-50 animate-in fade-in-0 slide-in-from-top-2 duration-150"
                    onMouseEnter={() => handleMouseEnter(group.id)}
                    onMouseLeave={handleMouseLeave}
                  >
                    <div className="flex items-center gap-2.5 px-3 py-2 mb-2 border-b border-white/5">
                      <img
                        src={`/3d-icons/${group.icon}.svg`}
                        alt=""
                        className="w-5 h-5 object-contain"
                      />
                      <div>
                        <div className="text-[11px] font-mono uppercase text-[#E8B04B] font-semibold">
                          {group.label}
                        </div>
                        <div className="text-[10px] text-slate-400 truncate">
                          {group.description}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-1">
                      {group.items.filter(isItemEnabled).map((item) => {
                        const ItemIcon = item.icon;
                        const isCurrent = activeTab === item.id;

                        return (
                          <button
                            key={item.id}
                            id={`mega-tab-${item.id}`}
                            data-testid={`nav-item-${item.id}`}
                            onClick={() => {
                              onSelectTab(item.id);
                              setActiveGroupMenu(null);
                            }}
                            className={`w-full flex items-start gap-3 p-2.5 rounded-xl text-left transition-all ${
                              isCurrent
                                ? "bg-[#111833] text-[#EAF0FF] border border-white/15 shadow-sm"
                                : "hover:bg-white/5 text-slate-300 hover:text-white"
                            }`}
                          >
                            <div
                              className={`p-1.5 rounded-lg ${
                                isCurrent
                                  ? "bg-amber-500/20 text-[#E8B04B]"
                                  : "bg-white/5 text-slate-400"
                              }`}
                            >
                              <ItemIcon className="w-4 h-4" />
                            </div>
                            <div className="flex-1 min-w-0">
                              <div className="text-xs font-medium font-sans flex items-center justify-between">
                                <span>{item.label}</span>
                                {isCurrent && (
                                  <span className="w-1.5 h-1.5 rounded-full bg-[#E8B04B] animate-pulse" />
                                )}
                              </div>
                              <p className="text-[10px] text-slate-400 truncate mt-0.5">
                                {item.desc}
                              </p>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Command Palette Trigger + Status Cluster + Actions + Profile */}
        <div className="flex items-center space-x-2.5">
          {/* Quick Command Palette Button */}
          {onOpenCommandPalette && (
            <button
              onClick={onOpenCommandPalette}
              title="Quick Finder (Ctrl/Cmd+K)"
              className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#0B1020] border border-white/10 hover:border-white/20 text-slate-400 hover:text-slate-200 text-xs font-mono transition-colors"
            >
              <Search className="w-3.5 h-3.5 text-cyan-400" />
              <span>Search...</span>
              <kbd className="px-1.5 py-0.5 rounded bg-white/5 text-[10px] text-slate-400 border border-white/10">
                ⌘K
              </kbd>
            </button>
          )}

          {/* Persistent Live Status Cluster */}
          <div className="hidden xl:flex items-center space-x-1.5 text-[11px] font-mono">
            <span
              title="Connected to Flagsmith OSS Backend"
              className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300 flex items-center space-x-1.5"
            >
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span>Flagsmith</span>
            </span>

            <span
              title="Cryptographic Chain Invariant"
              className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300 flex items-center space-x-1.5"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
              <span>Ledger Valid</span>
            </span>

            {selfFlagsMeta.stale ? (
              <span
                title={selfFlagsMeta.last_error || "Self-flag sync is stale"}
                className="px-2.5 py-1 rounded-lg bg-amber-950/60 border border-amber-800 text-amber-300 flex items-center space-x-1"
              >
                <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                <span>Self-Flags Stale</span>
              </span>
            ) : (
              <span
                title="Flagsmith Self-Flags Active"
                className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300"
              >
                Self-Flags:{" "}
                <strong className="text-emerald-400">
                  {selfFlagsMeta.last_sync_at
                    ? new Date(selfFlagsMeta.last_sync_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "Active"}
                </strong>
              </span>
            )}
          </div>

          {/* Action Service Hero Button */}
          <button
            id="btn-action-service"
            onClick={onOpenActionDrawer}
            className="px-3 py-1.5 bg-gradient-to-r from-amber-500 via-orange-500 to-pink-500 hover:from-amber-400 hover:to-pink-400 text-white text-xs font-medium rounded-xl shadow-lg shadow-orange-950/50 transition-all flex items-center space-x-1.5 cursor-pointer"
          >
            <Shield className="w-3.5 h-3.5" />
            <span className="font-sans">Action Service</span>
          </button>

          {/* Sync Trigger */}
          <button
            onClick={handleSync}
            disabled={syncing}
            title="Poll Flagsmith API for latest flag snapshots"
            className="p-2 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/8 text-slate-300 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin text-cyan-400" : ""}`} />
          </button>

          {/* Glossary */}
          <button
            onClick={onOpenGlossary}
            title="Open Flagsmith & FlagAtlas Glossary"
            className="p-2 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/8 text-slate-300 transition-colors hidden sm:block"
          >
            <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
          </button>

          {/* User Profile & Logout (Never cut off) */}
          {user && (
            <div className="flex items-center space-x-2 pl-2 border-l border-white/10 shrink-0">
              <span className="text-xs font-mono text-slate-300 px-2 py-1 rounded-lg bg-[#0B1020] border border-white/8">
                {user.username}
              </span>
              <button
                onClick={onLogout}
                title="Logout"
                className="p-1.5 rounded-lg hover:bg-rose-500/10 text-slate-400 hover:text-rose-400 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* Mobile Hamburger */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-xl bg-[#0B1020] lg:hidden text-slate-300 border border-white/8"
            aria-label="Toggle mobile navigation"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Persistent Streamlined Secondary Strip: Active Group Items & Playwright Selectors */}
      <div className="border-t border-white/5 bg-[#06080F]/60 overflow-x-auto scrollbar-none px-4 sm:px-6 lg:px-8 py-1.5 flex items-center justify-between">
        <div className="flex items-center space-x-1 min-w-max">
          {groups
            .flatMap((g) => g.items)
            .filter(isItemEnabled)
            .map((item) => {
              const ItemIcon = item.icon;
              const isActive = activeTab === item.id;

              return (
                <button
                  key={item.id}
                  id={`nav-tab-${item.id}`}
                  onClick={() => onSelectTab(item.id)}
                  className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-lg text-xs font-mono transition-all ${
                    isActive
                      ? "bg-[#111833] text-[#E8B04B] border border-amber-500/30 shadow-sm"
                      : "text-slate-400 hover:text-slate-200 hover:bg-white/5 border border-transparent"
                  }`}
                >
                  <ItemIcon
                    className={`w-3 h-3 ${isActive ? "text-[#E8B04B]" : "text-slate-500"}`}
                  />
                  <span>{item.label}</span>
                </button>
              );
            })}
        </div>
        <div className="hidden xl:flex items-center space-x-2 text-[10px] font-mono text-slate-500 shrink-0 pl-4">
          <span>LAT 45.17N</span>
          <span>•</span>
          <span>LNG 122.28W</span>
        </div>
      </div>

      {/* Mobile Drawer (Accessible full-screen overlay) */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 top-16 bg-[#06080F]/95 backdrop-blur-2xl z-50 p-6 overflow-y-auto lg:hidden">
          <div className="space-y-6">
            {groups.map((group) => (
              <div key={group.id} className="space-y-2">
                <div className="text-xs font-mono uppercase text-[#E8B04B] tracking-wider font-semibold">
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
                        className={`flex items-center gap-3 p-3 rounded-xl border text-left ${
                          isCurrent
                            ? "bg-[#111833] text-[#E8B04B] border-amber-500/30"
                            : "bg-[#0B1020] text-slate-300 border-white/5"
                        }`}
                      >
                        <ItemIcon className="w-4 h-4" />
                        <div>
                          <div className="text-sm font-medium">{item.label}</div>
                          <div className="text-xs text-slate-400">{item.desc}</div>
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
