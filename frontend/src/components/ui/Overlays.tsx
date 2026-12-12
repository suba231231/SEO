import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { Button } from "./Button";

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, children }) => {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    ref.current?.focus();
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="ui-backdrop" onClick={onClose} role="presentation">
      <div
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="ui-modal"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="row between" style={{ marginBottom: "var(--space-4)" }}>
          <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>{title}</h2>
          <Button variant="icon" aria-label="Close modal" onClick={onClose}>
            <X size={16} />
          </Button>
        </div>
        {children}
      </div>
    </div>
  );
};

export const Drawer: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, children }) => {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="ui-backdrop" onClick={onClose} role="presentation">
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="ui-drawer"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="row between" style={{ marginBottom: "var(--space-4)" }}>
          <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>{title}</h2>
          <Button variant="icon" aria-label="Close drawer" onClick={onClose}>
            <X size={16} />
          </Button>
        </div>
        {children}
      </aside>
    </div>
  );
};

export const DropdownMenu: React.FC<{
  trigger: React.ReactNode;
  items: { label: string; onClick: () => void; danger?: boolean }[];
}> = ({ trigger, items }) => {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <div ref={ref} style={{ position: "relative", display: "inline-block" }}>
      <div onClick={() => setOpen((o) => !o)}>{trigger}</div>
      {open && (
        <div className="ui-popover" style={{ right: 0, left: "auto", minWidth: 180 }} role="menu">
          {items.map((it) => (
            <button
              key={it.label}
              type="button"
              role="menuitem"
              className="ui-option"
              style={{ color: it.danger ? "var(--color-danger)" : undefined }}
              onClick={() => {
                it.onClick();
                setOpen(false);
              }}
            >
              {it.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

interface ToastItem {
  id: number;
  message: string;
  tone: "success" | "error" | "info";
}

const ToastCtx = createContext<{
  pushToast: (message: string, tone?: "success" | "error" | "info") => void;
} | null>(null);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((message: string, tone: "success" | "error" | "info" = "info") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  return (
    <ToastCtx.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        style={{
          position: "fixed",
          bottom: 20,
          right: 20,
          zIndex: 100,
          display: "flex",
          flexDirection: "column",
          gap: 8,
          maxWidth: 380,
        }}
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className="ui-card ui-card-glass row between"
            style={{
              padding: "10px 14px",
              boxShadow: "var(--shadow-3)",
              borderColor:
                t.tone === "error"
                  ? "rgba(239, 68, 68, 0.45)"
                  : t.tone === "success"
                  ? "rgba(34, 197, 94, 0.45)"
                  : "var(--border-strong)",
            }}
          >
            <div className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
              {t.tone === "success" ? (
                <CheckCircle2 size={16} style={{ color: "var(--color-success)", flexShrink: 0 }} />
              ) : t.tone === "error" ? (
                <AlertCircle size={16} style={{ color: "var(--color-danger)", flexShrink: 0 }} />
              ) : (
                <Info size={16} style={{ color: "var(--color-info)", flexShrink: 0 }} />
              )}
              <span style={{ fontSize: "var(--text-sm)" }}>{t.message}</span>
            </div>
            <button
              type="button"
              aria-label="Dismiss notification"
              onClick={() => setToasts((p) => p.filter((x) => x.id !== t.id))}
              style={{ background: "transparent", border: 0, color: "var(--text-muted)", cursor: "pointer" }}
            >
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
};

export function useToast() {
  const ctx = useContext(ToastCtx);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
