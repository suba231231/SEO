import React from "react";
import { Check } from "lucide-react";

export const Checkbox: React.FC<{
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  disabled?: boolean;
}> = ({ checked, onChange, label, disabled = false }) => (
  <button
    type="button"
    role="checkbox"
    aria-checked={checked}
    disabled={disabled}
    onClick={() => onChange(!checked)}
    className="row"
    style={{
      background: "transparent",
      border: 0,
      padding: 0,
      cursor: disabled ? "not-allowed" : "pointer",
      color: "var(--text-primary)",
      font: "inherit",
      fontSize: "var(--text-sm)",
      gap: "var(--space-2)",
    }}
  >
    <span
      style={{
        width: 18,
        height: 18,
        borderRadius: 5,
        border: `1px solid ${checked ? "var(--brand-indigo)" : "var(--border-strong)"}`,
        background: checked ? "var(--brand-gradient)" : "var(--bg-raised)",
        display: "grid",
        placeItems: "center",
        color: "#fff",
        transition: "all var(--motion-fast) var(--ease-standard)",
      }}
    >
      {checked && <Check size={12} strokeWidth={3} />}
    </span>
    {label && <span>{label}</span>}
  </button>
);

export const Switch: React.FC<{
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  description?: string;
}> = ({ checked, onChange, label, description }) => (
  <div className="row" style={{ alignItems: "flex-start", gap: "var(--space-3)" }}>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label || "Toggle"}
      onClick={() => onChange(!checked)}
      style={{
        width: 40,
        height: 22,
        borderRadius: "var(--radius-full)",
        border: `1px solid ${checked ? "transparent" : "var(--border-strong)"}`,
        background: checked ? "var(--brand-gradient)" : "var(--bg-raised)",
        padding: 2,
        cursor: "pointer",
        display: "flex",
        alignItems: "center",
        justifyContent: checked ? "flex-end" : "flex-start",
        flexShrink: 0,
        transition: "all var(--motion-fast) var(--ease-standard)",
      }}
    >
      <span
        style={{
          width: 16,
          height: 16,
          borderRadius: "var(--radius-full)",
          background: "#fff",
          boxShadow: "var(--shadow-1)",
        }}
      />
    </button>
    {(label || description) && (
      <div style={{ display: "flex", flexDirection: "column" }}>
        {label && <span style={{ fontSize: "var(--text-sm)", fontWeight: 500 }}>{label}</span>}
        {description && <span className="muted" style={{ fontSize: "var(--text-xs)" }}>{description}</span>}
      </div>
    )}
  </div>
);

export const Tabs: React.FC<{
  value: string;
  onChange: (val: string) => void;
  items: { value: string; label: string }[];
}> = ({ value, onChange, items }) => (
  <div
    role="tablist"
    style={{
      display: "inline-flex",
      background: "var(--bg-raised)",
      border: "1px solid var(--border-subtle)",
      borderRadius: "var(--radius-sm)",
      padding: 3,
      gap: 2,
    }}
  >
    {items.map((item) => {
      const active = item.value === value;
      return (
        <button
          key={item.value}
          type="button"
          role="tab"
          aria-selected={active}
          onClick={() => onChange(item.value)}
          style={{
            border: 0,
            borderRadius: 6,
            padding: "5px 12px",
            fontSize: "var(--text-xs)",
            fontWeight: 600,
            cursor: "pointer",
            background: active ? "var(--brand-gradient)" : "transparent",
            color: active ? "#fff" : "var(--text-secondary)",
            transition: "all var(--motion-fast) var(--ease-standard)",
          }}
        >
          {item.label}
        </button>
      );
    })}
  </div>
);
