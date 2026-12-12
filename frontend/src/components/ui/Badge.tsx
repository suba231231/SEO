import React, { useState } from "react";

export type BadgeTone = "neutral" | "brand" | "success" | "warning" | "danger" | "info";

const TONE_STYLES: Record<BadgeTone, React.CSSProperties> = {
  neutral: { background: "var(--bg-raised)", color: "var(--text-secondary)", borderColor: "var(--border-subtle)" },
  brand: { background: "rgba(99, 102, 241, 0.16)", color: "var(--brand-indigo)", borderColor: "rgba(99, 102, 241, 0.35)" },
  success: { background: "rgba(34, 197, 94, 0.14)", color: "var(--color-success)", borderColor: "rgba(34, 197, 94, 0.35)" },
  warning: { background: "rgba(245, 158, 11, 0.14)", color: "var(--color-warning)", borderColor: "rgba(245, 158, 11, 0.35)" },
  danger: { background: "rgba(239, 68, 68, 0.14)", color: "var(--color-danger)", borderColor: "rgba(239, 68, 68, 0.35)" },
  info: { background: "rgba(56, 189, 248, 0.14)", color: "var(--color-info)", borderColor: "rgba(56, 189, 248, 0.35)" },
};

export const Badge: React.FC<{
  tone?: BadgeTone;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({ tone = "neutral", children, style }) => (
  <span className="ui-badge" style={{ ...TONE_STYLES[tone], ...style }}>
    {children}
  </span>
);

export const Tooltip: React.FC<{
  content: string;
  children: React.ReactNode;
}> = ({ content, children }) => {
  const [open, setOpen] = useState(false);
  return (
    <span
      style={{ position: "relative", display: "inline-flex" }}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      {open && content && (
        <span
          role="tooltip"
          style={{
            position: "absolute",
            bottom: "calc(100% + 6px)",
            left: "50%",
            transform: "translateX(-50%)",
            background: "var(--bg-raised)",
            color: "var(--text-primary)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-sm)",
            padding: "4px 8px",
            fontSize: "var(--text-xs)",
            whiteSpace: "nowrap",
            maxWidth: "360px",
            overflow: "hidden",
            textOverflow: "ellipsis",
            boxShadow: "var(--shadow-2)",
            zIndex: 70,
            pointerEvents: "none",
          }}
        >
          {content}
        </span>
      )}
    </span>
  );
};
