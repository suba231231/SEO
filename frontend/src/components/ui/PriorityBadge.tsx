import React, { useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  BookOpen,
  Compass,
  Info,
  ShieldAlert,
  ShoppingBag,
  Zap,
} from "lucide-react";

const SEV_META: Record<string, { color: string; bg: string; icon: React.ReactNode; label: string }> = {
  critical: { color: "var(--sev-critical)", bg: "rgba(239, 68, 68, 0.14)", icon: <AlertOctagon size={12} />, label: "Critical" },
  high: { color: "var(--sev-high)", bg: "rgba(249, 115, 22, 0.14)", icon: <ShieldAlert size={12} />, label: "High" },
  medium: { color: "var(--sev-medium)", bg: "rgba(245, 158, 11, 0.14)", icon: <AlertTriangle size={12} />, label: "Medium" },
  low: { color: "var(--sev-low)", bg: "rgba(100, 116, 139, 0.16)", icon: <Info size={12} />, label: "Low" },
};

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
  const m = SEV_META[severity.toLowerCase()] || SEV_META.low;
  return (
    <span className="ui-badge" style={{ color: m.color, background: m.bg, borderColor: m.color }}>
      {m.icon}
      <span>{m.label}</span>
    </span>
  );
};

export const PriorityBadge: React.FC<{
  band: string;
  score: number;
  breakdown?: Record<string, unknown>;
}> = ({ band, score, breakdown }) => {
  const [open, setOpen] = useState(false);
  const m = SEV_META[band.toLowerCase()] || SEV_META.low;

  return (
    <span style={{ position: "relative", display: "inline-block" }}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="ui-badge tabular mono"
        style={{ color: m.color, background: m.bg, borderColor: m.color, cursor: "pointer" }}
        title="Click for priority factor breakdown"
      >
        {m.icon}
        <span>{band}</span>
        <span>{score.toFixed(0)}</span>
      </button>
      {open && breakdown && (
        <div className="ui-popover" style={{ minWidth: 230, padding: 12 }}>
          <div style={{ fontSize: "var(--text-xs)", fontWeight: 700, marginBottom: 6 }}>
            Priority Factor Breakdown
          </div>
          {["business_impact", "severity", "reach", "ease", "confidence"].map((k) =>
            breakdown[k] !== undefined ? (
              <div key={k} className="row between" style={{ fontSize: "var(--text-xs)", padding: "2px 0" }}>
                <span className="muted">{k.replace("_", " ")}</span>
                <span className="mono tabular">{Number(breakdown[k]).toFixed(2)}</span>
              </div>
            ) : null
          )}
        </div>
      )}
    </span>
  );
};

const INTENT_META: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
  informational: { color: "var(--intent-informational)", icon: <BookOpen size={12} />, label: "Informational" },
  navigational: { color: "var(--intent-navigational)", icon: <Compass size={12} />, label: "Navigational" },
  commercial: { color: "var(--intent-commercial)", icon: <ShoppingBag size={12} />, label: "Commercial" },
  transactional: { color: "var(--intent-transactional)", icon: <Zap size={12} />, label: "Transactional" },
};

export const IntentBadge: React.FC<{ intent: string }> = ({ intent }) => {
  const m = INTENT_META[intent.toLowerCase()] || INTENT_META.informational;
  return (
    <span
      className="ui-badge"
      style={{
        color: m.color,
        background: "var(--bg-raised)",
        borderColor: m.color,
      }}
    >
      {m.icon}
      <span>{m.label}</span>
    </span>
  );
};
