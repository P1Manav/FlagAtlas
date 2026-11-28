import React from "react";

// --- GlassPanel / Card ---
export interface GlassPanelProps extends React.HTMLAttributes<HTMLDivElement> {
  elevated?: boolean;
  glow?: "brass" | "cyan" | "magenta" | "azure" | "terracotta" | "peach" | "sky" | "none";
  hoverEffect?: boolean;
}

export const GlassPanel: React.FC<GlassPanelProps> = ({
  elevated = false,
  glow = "none",
  hoverEffect = false,
  className = "",
  children,
  ...props
}) => {
  const glowStyles = {
    azure: "shadow-[0_0_28px_rgba(204,255,255,0.22)] border-[#CCFFFF]/30",
    cyan: "shadow-[0_0_28px_rgba(204,255,255,0.25)] border-[#CCFFFF]/40",
    sky: "shadow-[0_0_28px_rgba(204,255,255,0.2)] border-[#CCFFFF]/30",
    terracotta: "shadow-[0_0_28px_rgba(228,146,96,0.22)] border-[#E49260]/30",
    peach: "shadow-[0_0_28px_rgba(255,182,134,0.22)] border-[#FFB686]/30",
    brass: "shadow-[0_0_28px_rgba(255,182,134,0.22)] border-[#FFB686]/30",
    magenta: "shadow-[0_0_28px_rgba(204,255,255,0.22)] border-[#CCFFFF]/30",
    none: "",
  }[glow];

  return (
    <div
      className={`rounded-2xl transition-all duration-300 ${
        elevated ? "glass-panel-elevated" : "glass-panel"
      } ${glowStyles} ${
        hoverEffect ? "hover:border-[#CCFFFF]/50 hover:shadow-2xl hover:-translate-y-0.5" : ""
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};

// --- RiskBadge ---
export type RiskLevel = "low" | "medium" | "med" | "high" | "critical" | "crit" | "vulnerable" | "vuln" | string;

export const RiskBadge: React.FC<{ level: RiskLevel; score?: number; className?: string }> = ({
  level,
  score,
  className = "",
}) => {
  const normalized = level.toLowerCase();
  let color = "bg-slate-800/80 text-slate-300 border-slate-700";
  let dotColor = "bg-slate-400";

  // Strict 3-color status: Bad=Red, Warning/Middle=Yellow/Orangish, Good=Green
  if (normalized.includes("crit") || normalized.includes("vuln")) {
    // Bad = Red
    color = "bg-rose-500/15 text-rose-400 border-rose-500/40 shadow-[0_0_12px_rgba(244,63,94,0.25)]";
    dotColor = "bg-rose-400";
  } else if (normalized.includes("high") || normalized.includes("med")) {
    // Middle / Warning = Yellow/Orangish
    color = "bg-[#FFB686]/15 text-[#FFB686] border-[#FFB686]/40 shadow-[0_0_10px_rgba(255,182,134,0.2)]";
    dotColor = "bg-[#FFB686]";
  } else if (normalized.includes("low") || normalized.includes("good")) {
    // Good = Green
    color = "bg-emerald-500/15 text-emerald-400 border-emerald-500/40 shadow-[0_0_10px_rgba(34,197,94,0.2)]";
    dotColor = "bg-emerald-400";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-mono font-medium border ${color} ${className}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dotColor}`} />
      <span className="capitalize">{level}</span>
      {score !== undefined && <span className="opacity-75">({score})</span>}
    </span>
  );
};

// --- StatusPill ---
export const StatusPill: React.FC<{
  status: "active" | "blocked" | "unreachable" | "vulnerable" | "verified" | "drift" | string;
  label?: string;
  className?: string;
}> = ({ status, label, className = "" }) => {
  const norm = status.toLowerCase();
  let styles = "bg-slate-800/80 text-slate-300 border-slate-700";

  // Strict 3-color status: Good=Green, Warning/Middle=Yellow/Orangish, Bad=Red
  if (norm === "active" || norm === "verified" || norm === "healthy" || norm === "valid") {
    styles = "bg-emerald-500/15 text-emerald-400 border-emerald-500/40 shadow-[0_0_10px_rgba(34,197,94,0.2)]";
  } else if (norm === "blocked" || norm === "drift" || norm === "warning" || norm === "stale") {
    styles = "bg-[#FFB686]/15 text-[#FFB686] border-[#FFB686]/40 shadow-[0_0_10px_rgba(255,182,134,0.2)]";
  } else if (norm === "vulnerable" || norm === "critical" || norm === "error") {
    styles = "bg-rose-500/15 text-rose-400 border-rose-500/40 animate-pulse shadow-[0_0_12px_rgba(244,63,94,0.25)]";
  } else if (norm === "unreachable") {
    styles = "bg-slate-800/80 text-slate-400 border-slate-700";
  }

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-mono border ${styles} ${className}`}
    >
      {label || status}
    </span>
  );
};

// --- Stat / Metric Card ---
export const Stat: React.FC<{
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: string; // name in /3d-icons/*.svg
  change?: string;
  trend?: "up" | "down" | "neutral";
  className?: string;
}> = ({ title, value, subtitle, icon, change, trend, className = "" }) => {
  return (
    <GlassPanel className={`p-5 flex flex-col justify-between ${className}`} hoverEffect>
      <div className="flex items-start justify-between">
        <div>
          <span className="text-xs font-mono uppercase tracking-wider text-[#8FA0C4]">{title}</span>
          <div className="mt-2 text-2xl lg:text-3xl font-serif text-[#EAF0FF] font-semibold tracking-tight">
            {value}
          </div>
        </div>
        {icon && (
          <img
            src={`/3d-icons/${icon}.svg`}
            alt={title}
            className="w-10 h-10 object-contain drop-shadow-md select-none pointer-events-none"
            loading="lazy"
          />
        )}
      </div>
      {(subtitle || change) && (
        <div className="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-xs">
          {subtitle && <span className="text-slate-400">{subtitle}</span>}
          {change && (
            <span
              className={`font-mono ${
                trend === "up"
                  ? "text-emerald-400"
                  : trend === "down"
                  ? "text-red-400"
                  : "text-slate-400"
              }`}
            >
              {change}
            </span>
          )}
        </div>
      )}
    </GlassPanel>
  );
};

// --- MonoLabel (Cartographer Coordinate Motif) ---
export const MonoLabel: React.FC<{
  text: string;
  coordinate?: string;
  accent?: boolean;
  className?: string;
}> = ({ text, coordinate, accent = false, className = "" }) => {
  return (
    <div className={`inline-flex items-center gap-2 text-[11px] font-mono tracking-widest uppercase ${className}`}>
      <span className={accent ? "text-[#FFB686]" : "text-[#CCFFFF]"}>{text}</span>
      {coordinate && (
        <span className="px-1.5 py-0.5 rounded bg-white/5 text-slate-300 border border-white/10 text-[10px]">
          {coordinate}
        </span>
      )}
    </div>
  );
};

// --- CodeRef (file:line chip) ---
export const CodeRef: React.FC<{
  file: string;
  line?: number | string;
  onClick?: () => void;
  className?: string;
}> = ({ file, line, onClick, className = "" }) => {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#130031] hover:bg-[#2E0973] text-[#CCFFFF] border border-[#CCFFFF]/30 hover:border-[#CCFFFF]/60 text-xs font-mono transition-colors ${className}`}
    >
      <span className="opacity-70 text-slate-400">code:</span>
      <span className="truncate max-w-[200px]">{file}</span>
      {line !== undefined && <span className="text-[#FFC7A0]">:{line}</span>}
    </button>
  );
};

// --- KeyValue Pair ---
export const KeyValue: React.FC<{ label: string; value: React.ReactNode; mono?: boolean }> = ({
  label,
  value,
  mono = false,
}) => (
  <div className="flex items-center justify-between py-1.5 text-xs border-b border-white/5">
    <span className="text-[#9BB3D6]">{label}</span>
    <span className={`text-[#F0F6FF] ${mono ? "font-mono" : ""}`}>{value}</span>
  </div>
);

// --- EmptyState with 3D Icon ---
export const EmptyState: React.FC<{
  title: string;
  description: string;
  icon?: string;
  action?: React.ReactNode;
}> = ({ title, description, icon = "compass", action }) => {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
      <div className="relative mb-5">
        <div className="absolute inset-0 bg-[#CCFFFF]/15 blur-2xl rounded-full" />
        <img
          src={`/3d-icons/${icon}.svg`}
          alt={title}
          className="relative w-20 h-20 object-contain mx-auto drop-shadow-xl select-none"
        />
      </div>
      <h3 className="text-xl font-serif text-[#F0F6FF] font-medium">{title}</h3>
      <p className="mt-2 text-sm text-[#9BB3D6] max-w-md">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
};

// --- Skeleton Loader ---
export const Skeleton: React.FC<{ className?: string }> = ({ className = "" }) => {
  return <div className={`animate-pulse rounded-lg bg-white/5 ${className}`} />;
};

// --- Segmented Control ---
export interface SegmentOption<T extends string> {
  id: T;
  label: string;
  icon?: React.ReactNode;
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  className = "",
}: {
  options: SegmentOption<T>[];
  value: T;
  onChange: (val: T) => void;
  className?: string;
}) {
  return (
    <div
      className={`inline-flex p-1 rounded-xl bg-[#1F044D] border border-[#CCFFFF]/20 ${className}`}
      role="tablist"
    >
      {options.map((opt) => {
        const active = opt.id === value;
        return (
          <button
            key={opt.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(opt.id)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono transition-all ${
              active
                ? "bg-[#2E0973] text-[#CCFFFF] border border-[#CCFFFF]/40 shadow-[0_0_12px_rgba(204,255,255,0.25)] font-semibold"
                : "text-slate-400 hover:text-[#CCFFFF]"
            }`}
          >
            {opt.icon}
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

// --- SidePanel Drawer ---
export const SidePanel: React.FC<{
  isOpen: boolean;
  onClose: () => void;
  title: string;
  eyebrow?: string;
  children: React.ReactNode;
  width?: string;
}> = ({ isOpen, onClose, title, eyebrow, children, width = "max-w-xl" }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/75 backdrop-blur-sm transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />
      {/* Drawer */}
      <div
        className={`relative z-10 w-full ${width} h-full bg-[#1F044D] border-l border-[#CCFFFF]/25 shadow-2xl flex flex-col overflow-hidden animate-in slide-in-from-right duration-300`}
      >
        <div className="p-6 border-b border-white/10 flex items-start justify-between bg-[#130031]/80">
          <div>
            {eyebrow && <div className="text-[10px] font-mono uppercase text-[#CCFFFF] tracking-widest">{eyebrow}</div>}
            <h2 className="text-2xl font-serif text-[#F8FAFC] mt-1 font-semibold">{title}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-[#CCFFFF] hover:bg-white/5 transition-colors"
            aria-label="Close panel"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6 space-y-6">{children}</div>
      </div>
    </div>
  );
};
