import React from "react";

// --- Surface Panel / Card ---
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
  const accentBorders: Record<string, string> = {
    azure: "border-[#2DD4BF]/25",
    cyan: "border-[#2DD4BF]/30",
    sky: "border-[#2DD4BF]/25",
    terracotta: "border-[#E5A03D]/25",
    peach: "border-[#E5A03D]/25",
    brass: "border-[#E5A03D]/25",
    magenta: "border-white/12",
    none: "",
  };

  return (
    <div
      className={`rounded-xl transition-[background-color,border-color] duration-150 ${
        elevated ? "glass-panel-elevated" : "glass-panel"
      } ${accentBorders[glow] || ""} ${
        hoverEffect ? "hover:border-white/20 hover:bg-[#151923]" : ""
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
  let color = "bg-[#1A1E28] text-[#A3A9B8] border-white/10";
  let dotColor = "bg-[#7A8296]";

  if (normalized.includes("crit") || normalized.includes("vuln")) {
    color = "bg-[#E5484D]/10 text-[#F87171] border-[#E5484D]/25";
    dotColor = "bg-[#E5484D]";
  } else if (normalized.includes("high") || normalized.includes("med")) {
    color = "bg-[#E5A03D]/10 text-[#FBBF24] border-[#E5A03D]/25";
    dotColor = "bg-[#E5A03D]";
  } else if (normalized.includes("low") || normalized.includes("good")) {
    color = "bg-[#4CC38A]/10 text-[#4CC38A] border-[#4CC38A]/25";
    dotColor = "bg-[#4CC38A]";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-xs font-mono font-normal border ${color} ${className}`}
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
  let styles = "bg-[#1A1E28] text-[#A3A9B8] border-white/10";

  if (norm === "active" || norm === "verified" || norm === "healthy" || norm === "valid") {
    styles = "bg-[#4CC38A]/10 text-[#4CC38A] border-[#4CC38A]/25";
  } else if (norm === "blocked" || norm === "drift" || norm === "warning" || norm === "stale") {
    styles = "bg-[#E5A03D]/10 text-[#FBBF24] border-[#E5A03D]/25";
  } else if (norm === "vulnerable" || norm === "critical" || norm === "error") {
    styles = "bg-[#E5484D]/12 text-[#F87171] border-[#E5484D]/30";
  } else if (norm === "unreachable") {
    styles = "bg-[#1A1E28] text-[#7A8296] border-white/8";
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
  icon?: string; // name in /3d-icons/*.svg (kept optional for compatibility)
  change?: string;
  trend?: "up" | "down" | "neutral";
  className?: string;
}> = ({ title, value, subtitle, icon: _icon, change, trend, className = "" }) => {
  return (
    <GlassPanel className={`p-5 flex flex-col justify-between ${className}`}>
      <div>
        <span className="text-xs font-sans text-[#A3A9B8]">{title}</span>
        <div className="mt-2 text-2xl lg:text-3xl font-mono text-[#EEF0F5] font-medium tracking-tight tabular-nums">
          {value}
        </div>
      </div>
      {(subtitle || change) && (
        <div className="mt-4 pt-3 border-t border-white/8 flex items-center justify-between text-xs gap-2">
          {subtitle && <span className="text-[#7A8296] truncate">{subtitle}</span>}
          {change && (
            <span
              className={`font-mono shrink-0 ${
                trend === "up"
                  ? "text-[#4CC38A]"
                  : trend === "down"
                  ? "text-[#E5484D]"
                  : "text-[#A3A9B8]"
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

// --- MonoLabel (Coordinate Section Label) ---
export const MonoLabel: React.FC<{
  text: string;
  coordinate?: string;
  accent?: boolean;
  className?: string;
}> = ({ text, coordinate, accent = false, className = "" }) => {
  return (
    <div className={`inline-flex items-center gap-2 text-xs font-mono ${className}`}>
      <span className={accent ? "text-[#2DD4BF]" : "text-[#A3A9B8]"}>{text}</span>
      {coordinate && (
        <span className="px-1.5 py-0.5 rounded bg-white/5 text-[#A3A9B8] border border-white/8 text-[11px]">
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
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#0B0D14] hover:bg-[#1A1E28] text-[#EEF0F5] border border-white/10 hover:border-[#2DD4BF]/40 text-xs font-mono transition-colors ${className}`}
    >
      <span className="text-[#7A8296]">code:</span>
      <span className="truncate max-w-[200px]">{file}</span>
      {line !== undefined && <span className="text-[#2DD4BF]">:{line}</span>}
    </button>
  );
};

// --- KeyValue Pair ---
export const KeyValue: React.FC<{ label: string; value: React.ReactNode; mono?: boolean }> = ({
  label,
  value,
  mono = false,
}) => (
  <div className="flex items-center justify-between py-2 text-xs border-b border-white/6">
    <span className="text-[#A3A9B8]">{label}</span>
    <span className={`text-[#EEF0F5] ${mono ? "font-mono" : ""}`}>{value}</span>
  </div>
);

// --- EmptyState ---
export const EmptyState: React.FC<{
  title: string;
  description: string;
  icon?: string;
  action?: React.ReactNode;
}> = ({ title, description, icon = "compass", action }) => {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
      <div className="mb-4 p-3 rounded-xl bg-[#181C26] border border-white/8">
        <img
          src={`/3d-icons/${icon}.svg`}
          alt={title}
          className="w-12 h-12 object-contain mx-auto opacity-85 select-none"
        />
      </div>
      <h3 className="text-lg font-medium text-[#EEF0F5]">{title}</h3>
      <p className="mt-2 text-sm text-[#A3A9B8] max-w-md">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
};

// --- Skeleton Loader (animation justified while fetching) ---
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
      className={`inline-flex p-1 rounded-lg bg-[#0B0D14] border border-white/10 ${className}`}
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
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-mono transition-colors ${
              active
                ? "bg-[#1A1E28] text-[#EEF0F5] border border-[#2DD4BF]/40 font-medium"
                : "text-[#7A8296] hover:text-[#EEF0F5] border border-transparent"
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
      <div
        className="fixed inset-0 bg-black/70 transition-opacity"
        onClick={onClose}
        aria-hidden="true"
      />
      <div
        className={`relative z-10 w-full ${width} h-full bg-[#11141C] border-l border-white/10 shadow-2xl flex flex-col overflow-hidden`}
      >
        <div className="p-6 border-b border-white/8 flex items-start justify-between bg-[#0B0D14]">
          <div>
            {eyebrow && <div className="text-xs font-mono text-[#2DD4BF]">{eyebrow}</div>}
            <h2 className="text-xl font-medium text-[#EEF0F5] mt-1">{title}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#7A8296] hover:text-[#EEF0F5] hover:bg-white/5 transition-colors"
            aria-label="Close panel"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6 space-y-6">{children}</div>
      </div>
    </div>
  );
};
