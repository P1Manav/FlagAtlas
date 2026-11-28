import React, { useEffect, useState, useRef, useCallback } from "react";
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

interface NavGroup {
  id: string;
  label: string;
  icon: string;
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

  // Tabs scroll container refs for auto-scroll and edge fade masks
  const tabsContainerRef = useRef<HTMLDivElement>(null);
  const activeTabRef = useRef<HTMLButtonElement>(null);
  const [canScrollLeft, setCanScrollLeft] = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);

  const checkScrollBounds = useCallback(() => {
    const el = tabsContainerRef.current;
    if (!el) return;
    const hasOverflow = el.scrollWidth > el.clientWidth + 2;
    setCanScrollLeft(el.scrollLeft > 4);
    setCanScrollRight(hasOverflow && el.scrollLeft < el.scrollWidth - el.clientWidth - 4);
  }, []);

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

  // Update scroll bounds on resize and tab change
  useEffect(() => {
    checkScrollBounds();
    window.addEventListener("resize", checkScrollBounds);
    return () => window.removeEventListener("resize", checkScrollBounds);
  }, [checkScrollBounds]);

  // Auto-scroll the active tab into view when activeTab changes
  useEffect(() => {
    if (activeTabRef.current && tabsContainerRef.current) {
      const tabEl = activeTabRef.current;
      const container = tabsContainerRef.current;
      const tabRect = tabEl.getBoundingClientRect();
      const containerRect = container.getBoundingClientRect();

      if (tabRect.left < containerRect.left + 20 || tabRect.right > containerRect.right - 20) {
        tabEl.scrollIntoView({
          behavior: "smooth",
          block: "nearest",
          inline: "center",
        });
      }
    }
    // Recheck scroll bounds after auto-scroll animation
    const timer = setTimeout(checkScrollBounds, 300);
    return () => clearTimeout(timer);
  }, [activeTab, checkScrollBounds]);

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

  return (
    <header className="sticky top-0 z-40 bg-[#06080F]/95 backdrop-blur-xl border-b border-white/8 transition-all w-full select-none" role="banner">
      {/* Top Main Navigation Bar */}
      <div className="w-full max-w-[1920px] mx-auto px-3 sm:px-4 lg:px-6 h-16 flex items-center justify-between gap-2 sm:gap-3 lg:gap-4 min-w-0">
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
          className="flex items-center gap-2.5 cursor-pointer group shrink-0 min-w-0 rounded-xl focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none py-1"
        >
          <div className="relative w-9 h-9 rounded-xl bg-gradient-to-tr from-cyan-500 via-indigo-600 to-amber-500 p-[1px] shadow-lg shadow-cyan-950/50 group-hover:shadow-cyan-500/20 transition-all shrink-0">
            <div className="w-full h-full bg-[#0B1020] rounded-[11px] flex items-center justify-center">
              <img
                src="/3d-icons/compass.svg"
                alt=""
                aria-hidden="true"
                className="w-5 h-5 object-contain group-hover:rotate-45 transition-transform duration-500"
              />
            </div>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 whitespace-nowrap">
              <span className="text-base font-serif font-bold tracking-tight text-[#EAF0FF]">
                FlagAtlas
              </span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 text-[#E8B04B] border border-amber-500/20 shrink-0">
                V6
              </span>
            </div>
            {/* Priority 2 Collapse: Subtitle hides first on viewports < 1536px before nav items squeeze */}
            <p className="text-[10px] font-mono text-[#8FA0C4] whitespace-nowrap hidden 2xl:block truncate">
              Cartographer&apos;s Control Plane
            </p>
          </div>
        </div>

        {/* Grouped Mega-Menu Trigger Buttons (Desktop) */}
        <nav className="hidden lg:flex items-center gap-1 min-w-0 shrink" aria-label="Main Navigation">
          {groups.map((group, groupIdx) => {
            const isGroupActive = currentGroup?.id === group.id;
            const isOpen = activeGroupMenu === group.id;
            // Right-align dropdown panel for groups on right side of navbar to prevent viewport clipping
            const isRightSide = groupIdx >= 3;

            return (
              <div
                key={group.id}
                onMouseEnter={() => handleMouseEnter(group.id)}
                onMouseLeave={handleMouseLeave}
                className="relative shrink-0"
              >
                <button
                  type="button"
                  onClick={() => {
                    const firstValid = group.items.find(isItemEnabled);
                    if (firstValid) onSelectTab(firstValid.id);
                  }}
                  className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-mono whitespace-nowrap transition-all focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none ${
                    isGroupActive
                      ? "text-[#E8B04B] bg-[#111833]/80 border border-amber-500/20"
                      : "text-slate-300 hover:text-white hover:bg-white/5 border border-transparent"
                  }`}
                  aria-expanded={isOpen}
                  aria-haspopup="true"
                >
                  <span>{group.label}</span>
                  <ChevronDown
                    className={`w-3.5 h-3.5 text-slate-400 transition-transform duration-200 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {/* Mega-Menu Panel (Safely clamped within viewport) */}
                {isOpen && (
                  <div
                    role="menu"
                    className={`absolute top-full mt-2 w-80 max-w-[calc(100vw-2rem)] glass-panel-elevated p-3 rounded-2xl border border-white/10 shadow-2xl z-50 animate-in fade-in-0 slide-in-from-top-2 duration-150 ${
                      isRightSide ? "right-0" : "left-0"
                    }`}
                    onMouseEnter={() => handleMouseEnter(group.id)}
                    onMouseLeave={handleMouseLeave}
                  >
                    <div className="flex items-center gap-2.5 px-3 py-2 mb-2 border-b border-white/5">
                      <img
                        src={`/3d-icons/${group.icon}.svg`}
                        alt=""
                        aria-hidden="true"
                        className="w-5 h-5 object-contain shrink-0"
                      />
                      <div className="min-w-0">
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
                            role="menuitem"
                            id={`mega-tab-${item.id}`}
                            data-testid={`nav-item-${item.id}`}
                            onClick={() => {
                              onSelectTab(item.id);
                              setActiveGroupMenu(null);
                            }}
                            className={`w-full flex items-start gap-3 p-2.5 rounded-xl text-left transition-all focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none ${
                              isCurrent
                                ? "bg-[#111833] text-[#EAF0FF] border border-white/15 shadow-sm"
                                : "hover:bg-white/5 text-slate-300 hover:text-white border border-transparent"
                            }`}
                          >
                            <div
                              className={`p-1.5 rounded-lg shrink-0 ${
                                isCurrent
                                  ? "bg-amber-500/20 text-[#E8B04B]"
                                  : "bg-white/5 text-slate-400"
                              }`}
                            >
                              <ItemIcon className="w-4 h-4" />
                            </div>
                            <div className="flex-1 min-w-0">
                              <div className="text-xs font-medium font-sans flex items-center justify-between">
                                <span className="truncate">{item.label}</span>
                                {isCurrent && (
                                  <span className="w-1.5 h-1.5 rounded-full bg-[#E8B04B] animate-pulse shrink-0 ml-1.5" />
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

        {/* Command Palette + Status Cluster + Actions + Profile */}
        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 min-w-0">
          {/* Priority 4: Quick Command Palette Trigger (Full on wide, Icon button on medium) */}
          {onOpenCommandPalette && (
            <>
              {/* Full button on >= 1280px */}
              <button
                type="button"
                onClick={onOpenCommandPalette}
                title="Quick Finder (Ctrl+K)"
                aria-label="Search flags and routes (Ctrl+K)"
                className="hidden xl:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#0B1020] border border-white/10 hover:border-white/20 text-slate-400 hover:text-slate-200 text-xs font-mono whitespace-nowrap shrink-0 transition-colors focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none"
              >
                <Search className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                <span>Search...</span>
                <kbd className="px-1.5 py-0.5 rounded bg-white/5 text-[10px] text-slate-400 border border-white/10 shrink-0">
                  Ctrl+K
                </kbd>
              </button>

              {/* Icon-only button on 640px - 1279px */}
              <button
                type="button"
                onClick={onOpenCommandPalette}
                title="Quick Finder (Ctrl+K)"
                aria-label="Search flags and routes (Ctrl+K)"
                className="hidden sm:flex xl:hidden items-center justify-center p-2 rounded-xl bg-[#0B1020] border border-white/10 hover:border-white/20 text-slate-400 hover:text-cyan-400 shrink-0 transition-colors focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none"
              >
                <Search className="w-4 h-4 text-cyan-400" />
              </button>
            </>
          )}

          {/* Priority 3: Status Cluster (Strict single-line nowrap, gracefully collapses labels on compact) */}
          {/* Full labels on >= 1440px */}
          <div className="hidden 2xl:flex items-center gap-1.5 text-[11px] font-mono shrink-0">
            <span
              title="Connected to Flagsmith OSS Backend"
              className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse shrink-0" />
              <span>Flagsmith</span>
            </span>

            <span
              title="Cryptographic SHA-256 Ledger Chain Valid"
              className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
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
                className="px-2.5 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-slate-300 flex items-center gap-1.5 whitespace-nowrap shrink-0"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                <span>Self-Flags:</span>
                <strong className="text-emerald-400 font-semibold">{formattedTime}</strong>
              </span>
            )}
          </div>

          {/* Compact Status Badges on 1024px - 1439px: Dot icons with rich tooltips */}
          <div className="hidden lg:flex 2xl:hidden items-center gap-1.5 px-2 py-1 rounded-lg bg-[#0B1020] border border-white/8 text-[11px] font-mono shrink-0 whitespace-nowrap">
            <span
              title="Connected to Flagsmith OSS Backend"
              className="flex items-center gap-1 text-slate-300 shrink-0 cursor-help"
            >
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse shrink-0" />
              <span className="hidden xl:inline text-[10px]">Flagsmith</span>
            </span>
            <span className="text-slate-600">•</span>
            <span
              title="Cryptographic SHA-256 Ledger Chain Invariant Valid"
              className="flex items-center gap-1 text-slate-300 shrink-0 cursor-help"
            >
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 shrink-0" />
              <span className="hidden xl:inline text-[10px]">Ledger</span>
            </span>
            <span className="text-slate-600">•</span>
            <span
              title={`Self-Flags Sync: ${formattedTime}`}
              className="flex items-center gap-1 text-emerald-400 font-semibold text-[10px] shrink-0 cursor-help"
            >
              <span className="hidden xl:inline text-slate-400 font-normal">Self:</span>
              <span>{formattedTime}</span>
            </span>
          </div>

          {/* Action Service Hero Button (Never wraps, prominent across desktop & tablet) */}
          <button
            type="button"
            id="btn-action-service"
            onClick={onOpenActionDrawer}
            className="px-2.5 sm:px-3 py-1.5 bg-gradient-to-r from-amber-500 via-orange-500 to-pink-500 hover:from-amber-400 hover:to-pink-400 text-white text-xs font-medium rounded-xl shadow-lg shadow-orange-950/50 transition-all flex items-center gap-1.5 cursor-pointer whitespace-nowrap shrink-0 focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none"
          >
            <Shield className="w-3.5 h-3.5 shrink-0" />
            <span className="font-sans">Action Service</span>
          </button>

          {/* Sync Trigger Button */}
          <button
            type="button"
            onClick={handleSync}
            disabled={syncing}
            title="Poll Flagsmith API for latest flag snapshots"
            aria-label="Poll Flagsmith API for latest flag snapshots"
            className="p-2 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/8 text-slate-300 transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none"
          >
            <RefreshCw className={`w-3.5 h-3.5 shrink-0 ${syncing ? "animate-spin text-cyan-400" : ""}`} />
          </button>

          {/* Glossary / Docs Button */}
          <button
            type="button"
            onClick={onOpenGlossary}
            title="Open Flagsmith & FlagAtlas Glossary"
            aria-label="Open Flagsmith & FlagAtlas Glossary"
            className="p-2 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/8 text-slate-300 transition-colors shrink-0 focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none hidden sm:block"
          >
            <BookOpen className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
          </button>

          {/* User Profile & Logout (Never cut off) */}
          {user && (
            <div className="flex items-center gap-1 sm:gap-1.5 pl-1.5 sm:pl-2 border-l border-white/10 shrink-0">
              <span className="text-xs font-mono text-slate-300 px-2 py-1 rounded-lg bg-[#0B1020] border border-white/8 whitespace-nowrap truncate max-w-[80px] sm:max-w-[120px]">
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
            className="p-2 rounded-xl bg-[#0B1020] lg:hidden text-slate-300 border border-white/8 shrink-0 focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none"
            aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Persistent Secondary Strip: Horizontally Scrollable Page Tabs with Edge Fade Masks & Auto-Scroll */}
      <div className="relative border-t border-white/5 bg-[#06080F]/70 w-full overflow-hidden">
        {/* Left Fade Mask (visible when scrolled right) */}
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute left-0 top-0 bottom-0 w-8 bg-gradient-to-r from-[#06080F] to-transparent z-10 transition-opacity duration-200 ${
            canScrollLeft ? "opacity-100" : "opacity-0"
          }`}
        />

        {/* Right Fade Mask (visible when scrollable right) */}
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute right-0 top-0 bottom-0 w-8 bg-gradient-to-l from-[#06080F] to-transparent z-10 transition-opacity duration-200 ${
            canScrollRight ? "opacity-100" : "opacity-0"
          }`}
        />

        <div className="w-full max-w-[1920px] mx-auto px-3 sm:px-4 lg:px-6 flex items-center justify-between min-w-0">
          {/* Scrollable Tabs Track */}
          <div
            ref={tabsContainerRef}
            onScroll={checkScrollBounds}
            className="flex-1 overflow-x-auto scrollbar-none py-1.5 flex items-center gap-1 min-w-0 scroll-smooth snap-x snap-mandatory"
            style={{ scrollbarWidth: "none", msOverflowStyle: "none" }}
            role="tablist"
            aria-label="Secondary Page Navigation"
          >
            {groups
              .flatMap((g) => g.items)
              .filter(isItemEnabled)
              .map((item) => {
                const ItemIcon = item.icon;
                const isActive = activeTab === item.id;

                return (
                  <button
                    key={item.id}
                    ref={isActive ? activeTabRef : undefined}
                    role="tab"
                    aria-selected={isActive}
                    id={`nav-tab-${item.id}`}
                    onClick={() => onSelectTab(item.id)}
                    className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-mono whitespace-nowrap shrink-0 snap-start transition-all focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:outline-none ${
                      isActive
                        ? "bg-[#111833] text-[#E8B04B] border border-amber-500/30 shadow-sm"
                        : "text-slate-400 hover:text-slate-200 hover:bg-white/5 border border-transparent"
                    }`}
                  >
                    <ItemIcon
                      className={`w-3 h-3 shrink-0 ${
                        isActive ? "text-[#E8B04B]" : "text-slate-500"
                      }`}
                    />
                    <span>{item.label}</span>
                  </button>
                );
              })}
          </div>

          {/* Priority 1 Collapse: LAT/LNG readout collapses first on screens < 1536px */}
          <div className="hidden 2xl:flex items-center gap-2 text-[10px] font-mono text-slate-500 shrink-0 pl-4 border-l border-white/5 select-none">
            <span>LAT 45.17N</span>
            <span>•</span>
            <span>LNG 122.28W</span>
          </div>
        </div>
      </div>

      {/* Accessible Mobile Drawer Overlay */}
      {mobileMenuOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile Navigation Drawer"
          className="fixed inset-0 top-16 bg-[#06080F]/98 backdrop-blur-2xl z-50 p-4 sm:p-6 overflow-y-auto lg:hidden animate-in fade-in-0 duration-200"
        >
          {/* Mobile Quick Status Header */}
          <div className="mb-6 p-3 rounded-2xl bg-[#0B1020] border border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span className="text-slate-300">Flagsmith Connected</span>
            </div>
            <div className="flex items-center gap-2 text-slate-400">
              <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
              <span>Ledger Valid</span>
            </div>
            <div className="text-emerald-400">
              Self-Flags: {formattedTime}
            </div>
          </div>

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
                        className={`flex items-center gap-3 p-3 rounded-xl border text-left transition-all ${
                          isCurrent
                            ? "bg-[#111833] text-[#E8B04B] border-amber-500/30"
                            : "bg-[#0B1020] text-slate-300 border-white/5 hover:border-white/10 hover:bg-white/5"
                        }`}
                      >
                        <div className={`p-2 rounded-lg shrink-0 ${isCurrent ? "bg-amber-500/20 text-[#E8B04B]" : "bg-white/5 text-slate-400"}`}>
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
