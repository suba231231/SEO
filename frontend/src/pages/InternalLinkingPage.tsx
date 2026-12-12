import React, { useState } from "react";
import { ArrowRight, Check, Link2, X } from "lucide-react";
import type { InternalLinkSuggestion } from "../types";
import { truncateText } from "../utils/safe";
import { Badge, Tooltip } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";

export const InternalLinkingPage: React.FC<{
  suggestions: InternalLinkSuggestion[];
  canGenerate: boolean;
  onGenerate: () => Promise<void>;
}> = ({ suggestions, canGenerate, onGenerate }) => {
  const [decisions, setDecisions] = useState<Record<string, "accepted" | "rejected">>({});
  const [running, setRunning] = useState(false);

  const run = async () => {
    setRunning(true);
    try {
      await onGenerate();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card className="row between">
        <div>
          <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>Internal Linking Suggestions</h2>
          <p className="muted" style={{ margin: "4px 0 0", fontSize: "var(--text-xs)" }}>
            Favours orphan and high-value pages; skips existing links, noindex, and 4xx/5xx targets.
          </p>
        </div>
        <Button variant="primary" loading={running} disabled={!canGenerate} onClick={run}>
          <Link2 size={15} /> Generate Suggestions
        </Button>
      </Card>

      {suggestions.length === 0 ? (
        <EmptyState
          title="No internal link suggestions yet"
          description="Run a crawl first, then generate contextual internal linking suggestions."
          actionLabel={canGenerate ? "Generate Suggestions" : undefined}
          onAction={canGenerate ? run : undefined}
        />
      ) : (
        <div style={{ display: "grid", gap: 12 }}>
          {suggestions.map((s) => {
            const state = decisions[s.id];
            return (
              <Card key={s.id} variant="interactive">
                <div className="row between" style={{ marginBottom: 8 }}>
                  <div className="row" style={{ gap: 8 }}>
                    <Tooltip content={s.source_url}>
                      <code className="mono" style={{ fontSize: "var(--text-xs)" }}>{truncateText(s.source_url, 36)}</code>
                    </Tooltip>
                    <ArrowRight size={14} className="muted" />
                    <Tooltip content={s.target_url}>
                      <code className="mono" style={{ fontSize: "var(--text-xs)", color: "var(--brand-cyan)" }}>{truncateText(s.target_url, 36)}</code>
                    </Tooltip>
                  </div>
                  <div className="row" style={{ gap: 8 }}>
                    <Badge tone="brand">{Math.round(s.relevance_score * 100)}% match</Badge>
                    {state && (
                      <Badge tone={state === "accepted" ? "success" : "neutral"}>
                        {state}
                      </Badge>
                    )}
                  </div>
                </div>
                <p style={{ margin: "0 0 8px", fontSize: "var(--text-sm)" }}>
                  Anchor: <Badge tone="info">{s.anchor_text}</Badge> · <span className="muted">{s.context_sentence}</span>
                </p>
                <div className="row between">
                  <span className="muted" style={{ fontSize: "var(--text-xs)" }}>{s.reason}</span>
                  <div className="row" style={{ gap: 6 }}>
                    <Button size="sm" variant="secondary" onClick={() => setDecisions((p) => ({ ...p, [s.id]: "accepted" }))}>
                      <Check size={13} /> Accept
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setDecisions((p) => ({ ...p, [s.id]: "rejected" }))}>
                      <X size={13} /> Reject
                    </Button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
