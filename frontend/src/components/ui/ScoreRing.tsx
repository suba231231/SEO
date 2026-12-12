import React from "react";

export const ScoreRing: React.FC<{
  score: number | null;
  size?: number;
}> = ({ score, size = 148 }) => {
  const stroke = 12;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const val = score !== null ? Math.max(0, Math.min(100, score)) : 0;
  const offset = c - (val / 100) * c;

  const band =
    score === null
      ? { label: "Run your first crawl", color: "var(--text-muted)" }
      : val >= 85
      ? { label: "Excellent", color: "var(--color-success)" }
      : val >= 70
      ? { label: "Good", color: "var(--brand-cyan)" }
      : val >= 50
      ? { label: "Needs Work", color: "var(--color-warning)" }
      : { label: "Critical", color: "var(--sev-critical)" };

  return (
    <div
      style={{
        position: "relative",
        width: size,
        height: size,
        display: "inline-grid",
        placeItems: "center",
      }}
      aria-label={score !== null ? `Site health score ${Math.round(val)} out of 100 (${band.label})` : "No crawl audited yet"}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <defs>
          <linearGradient id="scoreRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--brand-indigo)" />
            <stop offset="55%" stopColor="var(--brand-violet)" />
            <stop offset="100%" stopColor="var(--brand-cyan)" />
          </linearGradient>
        </defs>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--border-strong)"
          strokeWidth={stroke}
          strokeDasharray={score === null ? "6 6" : undefined}
        />
        {score !== null && (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="url(#scoreRingGrad)"
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={offset}
            transform={`rotate(-90 ${size / 2} ${size / 2})`}
            style={{ transition: "stroke-dashoffset var(--motion-slow) var(--ease-standard)" }}
          />
        )}
      </svg>
      <div style={{ position: "absolute", textAlign: "center" }}>
        <div className="tabular mono" style={{ fontSize: score !== null ? "var(--text-xl)" : "var(--text-sm)", fontWeight: 700, lineHeight: 1.1 }}>
          {score !== null ? Math.round(val) : "--"}
        </div>
        <div style={{ fontSize: "var(--text-xs)", color: band.color, fontWeight: 600, marginTop: 2 }}>
          {band.label}
        </div>
      </div>
    </div>
  );
};
