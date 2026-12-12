import React, { useEffect, useState } from "react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { Card } from "./Card";

interface StatCardProps {
  label: string;
  value: number;
  suffix?: string;
  delta?: number | null;
  sparkline?: number[];
  subtitle?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  suffix = "",
  delta,
  sparkline,
  subtitle,
}) => {
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduced || value === 0) {
      setDisplay(value);
      return;
    }
    let frame = 0;
    const totalFrames = 18;
    const timer = window.setInterval(() => {
      frame += 1;
      setDisplay(Math.round((value * frame) / totalFrames));
      if (frame >= totalFrames) window.clearInterval(timer);
    }, 18);
    return () => window.clearInterval(timer);
  }, [value]);

  const points = (sparkline && sparkline.length > 1 ? sparkline : [4, 6, 5, 8, 7, 10])
    .map((v, i, arr) => {
      const max = Math.max(...arr, 1);
      const x = (i / (arr.length - 1)) * 72;
      const y = 24 - (v / max) * 20;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <Card variant="stat">
      <div className="row between" style={{ alignItems: "flex-start" }}>
        <div>
          <div style={{ fontSize: "var(--text-xs)", textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--text-muted)", fontWeight: 600 }}>
            {label}
          </div>
          <div className="tabular mono" style={{ fontSize: "var(--text-xl)", fontWeight: 700, marginTop: 4 }}>
            {display}
            {suffix}
          </div>
        </div>
        <svg width="76" height="28" viewBox="0 0 76 28" aria-hidden="true">
          <polyline
            fill="none"
            stroke="var(--brand-cyan)"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={points}
          />
        </svg>
      </div>
      <div className="row between" style={{ marginTop: 10, fontSize: "var(--text-xs)" }}>
        <span className="muted">{subtitle || ""}</span>
        {delta !== undefined && delta !== null && (
          <span
            className="row tabular"
            style={{
              gap: 2,
              fontWeight: 600,
              color: delta >= 0 ? "var(--color-success)" : "var(--color-danger)",
            }}
          >
            {delta >= 0 ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
            {delta >= 0 ? `+${delta}` : delta}
          </span>
        )}
      </div>
    </Card>
  );
};
