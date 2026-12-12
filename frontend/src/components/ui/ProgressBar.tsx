import React from "react";

export const ProgressBar: React.FC<{
  value: number;
  max?: number;
  color?: string;
  label?: string;
}> = ({ value, max = 100, color = "var(--brand-gradient)", label }) => {
  const pct = Math.max(0, Math.min(100, (value / Math.max(max, 1)) * 100));
  return (
    <div
      role="progressbar"
      aria-valuenow={Math.round(pct)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
      style={{
        width: "100%",
        height: 8,
        borderRadius: "var(--radius-full)",
        background: "var(--bg-raised)",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          width: `${pct}%`,
          height: "100%",
          background: color,
          borderRadius: "var(--radius-full)",
          transition: "width var(--motion-slow) var(--ease-standard)",
        }}
      />
    </div>
  );
};

export const Skeleton: React.FC<{
  width?: string | number;
  height?: string | number;
  style?: React.CSSProperties;
}> = ({ width = "100%", height = 18, style }) => (
  <div
    className="ui-skeleton"
    aria-hidden="true"
    style={{ width, height, ...style }}
  />
);
