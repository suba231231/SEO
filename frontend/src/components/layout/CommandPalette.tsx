import React, { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";

export interface CommandItem {
  id: string;
  label: string;
  group: string;
  onRun: () => void;
}

export const CommandPalette: React.FC<{
  open: boolean;
  onClose: () => void;
  commands: CommandItem[];
}> = ({ open, onClose, commands }) => {
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter(
      (c) => c.label.toLowerCase().includes(q) || c.group.toLowerCase().includes(q)
    );
  }, [commands, query]);

  if (!open) return null;
  return (
    <div className="ui-backdrop" onClick={onClose} role="presentation">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        className="ui-modal"
        style={{ padding: 0, overflow: "hidden" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="row" style={{ padding: "12px 16px", borderBottom: "1px solid var(--border-subtle)" }}>
          <Search size={16} className="muted" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "Enter" && filtered[0]) {
                filtered[0].onRun();
                onClose();
              }
            }}
            placeholder="Jump to page or run action..."
            aria-label="Command search"
            style={{ border: 0, background: "transparent", color: "var(--text-primary)", width: "100%", outline: "none", fontSize: "var(--text-sm)" }}
          />
        </div>
        <div style={{ maxHeight: 320, overflowY: "auto", padding: 8 }}>
          {filtered.length === 0 ? (
            <div className="muted" style={{ padding: 16, textAlign: "center", fontSize: "var(--text-sm)" }}>
              No matching commands
            </div>
          ) : (
            filtered.map((c) => (
              <button
                key={c.id}
                type="button"
                className="ui-option"
                onClick={() => {
                  c.onRun();
                  onClose();
                }}
              >
                <span>{c.label}</span>
                <span className="muted" style={{ fontSize: "var(--text-xs)" }}>{c.group}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
