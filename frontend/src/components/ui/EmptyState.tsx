import React from "react";
import { Button } from "./Button";

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ title, description, actionLabel, onAction }) => (
  <div
    className="ui-card"
    style={{
      textAlign: "center",
      padding: "var(--space-10) var(--space-6)",
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      gap: "var(--space-3)",
    }}
  >
    <svg width="72" height="72" viewBox="0 0 72 72" fill="none" aria-hidden="true">
      <circle cx="36" cy="36" r="30" stroke="var(--border-strong)" strokeWidth="1.5" strokeDasharray="4 4" />
      <rect x="22" y="24" width="28" height="20" rx="4" stroke="var(--brand-indigo)" strokeWidth="2" />
      <path d="M27 36L33 31L38 35L45 29" stroke="var(--brand-cyan)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="45" cy="29" r="2.5" fill="var(--brand-violet)" />
    </svg>
    <h3 style={{ margin: 0, fontSize: "var(--text-lg)" }}>{title}</h3>
    <p className="muted" style={{ margin: 0, maxWidth: 440, fontSize: "var(--text-sm)" }}>
      {description}
    </p>
    {actionLabel && onAction && (
      <Button variant="primary" onClick={onAction} style={{ marginTop: "var(--space-2)" }}>
        {actionLabel}
      </Button>
    )}
  </div>
);
