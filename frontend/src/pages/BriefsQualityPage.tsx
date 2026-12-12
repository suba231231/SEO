import React, { useState } from "react";
import { AlertTriangle, FileText, Sparkles } from "lucide-react";
import type { Brief, QualityScore } from "../types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { QualityGatePanel } from "../components/ui/DomainCards";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { IntentBadge } from "../components/ui/PriorityBadge";
import { ProgressBar } from "../components/ui/ProgressBar";
import { ScoreRing } from "../components/ui/ScoreRing";
import { Select } from "../components/ui/Select";

export const BriefsQualityPage: React.FC<{
  briefs: Brief[];
  onCreateBrief: (kw: string, intent: string) => Promise<void>;
  onGenerateDraft: (briefId: string, stuffed: boolean) => Promise<QualityScore>;
}> = ({ briefs, onCreateBrief, onGenerateDraft }) => {
  const [kw, setKw] = useState("");
  const [intent, setIntent] = useState("informational");
  const [activeId, setActiveId] = useState<string>("");
  const [qualityScore, setQualityScore] = useState<QualityScore | null>(null);
  const [busy, setBusy] = useState(false);

  const selectedBrief = briefs.find((b) => b.id === activeId) || briefs[0] || null;

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!kw.trim()) return;
    setBusy(true);
    try {
      await onCreateBrief(kw.trim(), intent);
      setKw("");
    } finally {
      setBusy(false);
    }
  };

  const runDraft = async (stuffed: boolean) => {
    if (!selectedBrief) return;
    setBusy(true);
    try {
      const qs = await onGenerateDraft(selectedBrief.id, stuffed);
      setQualityScore(qs);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card>
        <h2 style={{ margin: "0 0 12px", fontSize: "var(--text-lg)" }}>SEO Briefs &amp; Anti-Stuffing Quality Gates</h2>
        <form onSubmit={create} className="row" style={{ alignItems: "flex-end" }}>
          <div style={{ flex: 1, minWidth: 220 }}>
            <Input label="Primary keyword" placeholder="e.g. kubernetes runtime security" value={kw} onChange={(e) => setKw(e.target.value)} required />
          </div>
          <Select
            label="Intent"
            value={intent}
            onChange={setIntent}
            options={[
              { value: "informational", label: "Informational" },
              { value: "commercial", label: "Commercial" },
              { value: "transactional", label: "Transactional" },
              { value: "navigational", label: "Navigational" },
            ]}
          />
          <Button type="submit" variant="primary" loading={busy}>
            <FileText size={15} /> Generate Brief
          </Button>
        </form>
      </Card>

      {!selectedBrief ? (
        <EmptyState
          title="No SEO briefs yet"
          description="Generate a schema-validated SEO brief above to build drafts and run anti-stuffing gates."
        />
      ) : (
        <div className="grid-2">
          <Card style={{ display: "grid", gap: 12 }}>
            <div className="row between">
              <div className="row">
                <strong>{selectedBrief.brief_json.primary_keyword}</strong>
                <IntentBadge intent={selectedBrief.brief_json.intent} />
              </div>
              {briefs.length > 1 && (
                <Select
                  ariaLabel="Select brief"
                  value={selectedBrief.id}
                  onChange={setActiveId}
                  options={briefs.map((b) => ({ value: b.id, label: b.brief_json.primary_keyword }))}
                />
              )}
            </div>

            <div className="muted" style={{ fontSize: "var(--text-xs)" }}>
              Goal: {selectedBrief.brief_json.goal}
            </div>

            <div>
              <h4 style={{ margin: "0 0 6px", fontSize: "var(--text-sm)" }}>Outline</h4>
              <div style={{ display: "grid", gap: 6 }}>
                {selectedBrief.brief_json.outline.map((o, idx) => (
                  <div key={idx} style={{ padding: "8px 10px", background: "var(--bg-raised)", borderRadius: "var(--radius-sm)", fontSize: "var(--text-xs)" }}>
                    <Badge tone="neutral">{o.level.toUpperCase()}</Badge>{" "}
                    <strong>{o.heading}</strong>
                  </div>
                ))}
              </div>
            </div>

            <div className="row">
              <Button variant="primary" loading={busy} onClick={() => runDraft(false)}>
                <Sparkles size={14} /> Generate Clean Draft
              </Button>
              <Button variant="danger" loading={busy} onClick={() => runDraft(true)}>
                <AlertTriangle size={14} /> Test Stuffed Draft Demo
              </Button>
            </div>

            {selectedBrief.draft_text && (
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  fontFamily: "var(--font-sans)",
                  fontSize: "var(--text-sm)",
                  background: "var(--bg-raised)",
                  padding: 14,
                  borderRadius: "var(--radius-sm)",
                  margin: 0,
                  border: selectedBrief.needs_human_review ? "1px solid var(--color-danger)" : "1px solid var(--border-subtle)",
                }}
              >
                {selectedBrief.draft_text}
              </pre>
            )}
          </Card>

          <Card style={{ display: "grid", gap: 14, alignContent: "start" }}>
            <div className="row between">
              <h3 style={{ margin: 0 }}>Quality &amp; Gate Checklist</h3>
              {selectedBrief.needs_human_review && (
                <Badge tone="danger">Human Review Required</Badge>
              )}
            </div>

            {qualityScore && (
              <div className="row between" style={{ padding: 12, background: "var(--bg-raised)", borderRadius: "var(--radius-md)" }}>
                <div style={{ display: "grid", gap: 6, flex: 1, marginRight: 16 }}>
                  <div className="row between" style={{ fontSize: "var(--text-xs)" }}><span>Relevance</span><span className="mono tabular">{qualityScore.relevance_score}/30</span></div>
                  <ProgressBar value={qualityScore.relevance_score} max={30} />
                  <div className="row between" style={{ fontSize: "var(--text-xs)" }}><span>Intent Match</span><span className="mono tabular">{qualityScore.intent_match_score}/25</span></div>
                  <ProgressBar value={qualityScore.intent_match_score} max={25} />
                  <div className="row between" style={{ fontSize: "var(--text-xs)" }}><span>Topic Coverage</span><span className="mono tabular">{qualityScore.topic_coverage_score}/30</span></div>
                  <ProgressBar value={qualityScore.topic_coverage_score} max={30} />
                  <div className="row between" style={{ fontSize: "var(--text-xs)" }}><span>Readability</span><span className="mono tabular">{qualityScore.readability_score}/15</span></div>
                  <ProgressBar value={qualityScore.readability_score} max={15} />
                </div>
                <ScoreRing score={qualityScore.total_score} size={112} />
              </div>
            )}

            <QualityGatePanel gateResults={selectedBrief.gate_results} />
          </Card>
        </div>
      )}
    </div>
  );
};
