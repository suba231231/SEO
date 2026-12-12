import React, { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown, Search } from "lucide-react";

export interface SelectOption {
  value: string;
  label: string;
}

interface SelectProps {
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  label?: string;
  ariaLabel?: string;
  searchable?: boolean;
  disabled?: boolean;
}

export const Select: React.FC<SelectProps> = ({
  value,
  onChange,
  options,
  placeholder = "Select...",
  label,
  ariaLabel,
  searchable = false,
  disabled = false,
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const btnId = useId();

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const selected = options.find((o) => o.value === value);
  const filtered = searchable && query.trim()
    ? options.filter((o) => o.label.toLowerCase().includes(query.toLowerCase()))
    : options;

  return (
    <div ref={rootRef} className="ui-field" style={{ position: "relative", minWidth: 160 }}>
      {label && (
        <label className="ui-label" htmlFor={btnId}>
          {label}
        </label>
      )}
      <button
        id={btnId}
        type="button"
        disabled={disabled}
        aria-label={ariaLabel || label || placeholder}
        aria-haspopup="listbox"
        aria-expanded={open}
        className="ui-btn ui-btn-secondary"
        style={{ justifyContent: "space-between", width: "100%", fontWeight: 500 }}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      >
        <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
          {selected ? selected.label : placeholder}
        </span>
        <ChevronDown size={15} style={{ opacity: 0.7, flexShrink: 0 }} />
      </button>

      {open && (
        <div className="ui-popover" role="listbox" aria-label={ariaLabel || label || placeholder}>
          {searchable && (
            <div style={{ padding: "4px", display: "flex", alignItems: "center", gap: 6, borderBottom: "1px solid var(--border-subtle)", marginBottom: 4 }}>
              <Search size={14} className="muted" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search..."
                aria-label="Search options"
                style={{ border: 0, background: "transparent", color: "var(--text-primary)", width: "100%", fontSize: "var(--text-sm)", outline: "none" }}
              />
            </div>
          )}
          <div style={{ maxHeight: 220, overflowY: "auto" }}>
            {filtered.length === 0 ? (
              <div className="muted" style={{ padding: "8px 12px", fontSize: "var(--text-xs)" }}>
                No matches
              </div>
            ) : (
              filtered.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  role="option"
                  aria-selected={opt.value === value}
                  className="ui-option"
                  onClick={() => {
                    onChange(opt.value);
                    setOpen(false);
                    setQuery("");
                  }}
                >
                  <span>{opt.label}</span>
                  {opt.value === value && <Check size={14} style={{ color: "var(--brand-indigo)" }} />}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export const Combobox: React.FC<Omit<SelectProps, "searchable">> = (props) => (
  <Select {...props} searchable />
);
