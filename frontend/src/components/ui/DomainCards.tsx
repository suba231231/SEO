import React, { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Sparkles, Trash2, XCircle } from "lucide-react";
import type { ClusterItem, CrawlJob, GapResult } from "../../types";
import { safeHttpUrl, truncateText } from "../../utils/safe";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Card } from "./Card";
import { IntentBadge, PriorityBadge } from "./PriorityBadge";
import { ProgressBar } from "./ProgressBar";

export const CrawlProgress: React.FC<{
  job: CrawlJob;
  siteUrl?: string;
  onCancel?: (id: string) => void;
  onDelete?: (id: string) => void;
}> = ({ job, siteUrl, onCancel, onDelete }) => {
  const steps = ["Queued", "Crawling", "Analysing", "Done"];
  const activeIdx =
    job.status === "queued"
      ? 0
      : job.status === "running"
      ? 1
      : job.status === "completed"
      ? 3
      : 2;

  return (
    <Card>
      <div className="row between" style={{ marginBottom: 12 }}>
        <div className="row" style={{ flexWrap: "wrap" }}>
          <span className="mono" style={{ fontSize: "var(--text-sm)", fontWeight: 600 }}>
            Crawl #{job.id.slice(0, 8)}
          </span>
          {siteUrl && (
            <span className="mono muted" style={{ fontSize: "var(--text-xs)" }} title={siteUrl}>
              {truncateText(siteUrl, 48)}
            </span>
          )}
          <Badge tone={job.status === "completed" ? "success" : job.status === "cancelled" || job.status === "failed" ? "danger" : "brand"}>
            {job.status}
          </Badge>
        </div>
        <div className="row" style={{ gap: 6 }}>
          {(job.status === "queued" || job.status === "running") && onCancel && (
            <Button size="sm" variant="danger" onClick={() => onCancel(job.id)}>
              Cancel
            </Button>
          )}
          {job.status !== "queued" && job.status !== "running" && onDelete && (
            <Button size="sm" variant="ghost" aria-label={`Delete crawl ${job.id.slice(0, 8)}`} onClick={() => onDelete(job.id)}>
              <Trash2 size={14} /> Delete
            </Button>
          )}
        </div>
      </div>
      <div className="row between" style={{ marginBottom: 8, fontSize: "var(--text-xs)" }}>
        {steps.map((s, idx) => (
          <span key={s} style={{ fontWeight: idx <= activeIdx ? 700 : 400, color: idx <= activeIdx ? "var(--text-primary)" : "var(--text-muted)" }}>
            {s}
          </span>
        ))}
      </div>
      <ProgressBar value={job.pages_crawled} max={Math.max(job.max_pages, 1)} label="Crawl progress" />
      <div className="row between muted tabular" style={{ fontSize: "var(--text-xs)", marginTop: 8 }}>
        <span>{job.pages_crawled} crawled · {job.pages_failed} failed</span>
        <span>Rate limit: {job.rate_limit_rps} req/s</span>
      </div>
    </Card>
  );
};

export const ClusterCard: React.FC<{ cluster: ClusterItem }> = ({ cluster }) => {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? cluster.members : cluster.members.slice(0, 5);
  return (
    <Card variant="interactive">
      <div className="row between" style={{ marginBottom: 8 }}>
        <strong style={{ fontSize: "var(--text-base)" }}>{cluster.label}</strong>
        <Badge tone={cluster.is_outlier_bucket ? "warning" : "brand"}>
          {cluster.is_outlier_bucket ? "Outliers" : `Cohesion ${(cluster.cohesion_score * 100).toFixed(0)}%`}
        </Badge>
      </div>
      <div className="muted" style={{ fontSize: "var(--text-xs)", marginBottom: 8 }}>
        Representative: <span className="mono">{cluster.representative_keyword}</span>
      </div>
      <ProgressBar value={cluster.is_outlier_bucket ? 0 : cluster.cohesion_score * 100} label="Cluster cohesion" />
      <div className="row" style={{ gap: 6, marginTop: 12 }}>
        {shown.map((m) => (
          <Badge key={m} tone="neutral">{m}</Badge>
        ))}
      </div>
      {cluster.members.length > 5 && (
        <Button size="sm" variant="ghost" style={{ marginTop: 8 }} onClick={() => setExpanded((e) => !e)}>
          {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          {expanded ? "Show less" : `Show all ${cluster.members.length} keywords`}
        </Button>
      )}
    </Card>
  );
};

export const GapCard: React.FC<{
  gap: GapResult;
  priorityScore?: number;
  priorityBand?: string;
  whyItMatters?: string;
  onCreateBrief: (topic: string, intent: string) => void;
}> = ({ gap, priorityScore = 60, priorityBand = "High", whyItMatters, onCreateBrief }) => {
  const compUrl = safeHttpUrl(gap.competitor_evidence_url);
  return (
    <Card variant="interactive">
      <div className="row between" style={{ marginBottom: 10 }}>
        <div className="row" style={{ gap: 8 }}>
          <Badge tone={gap.classification === "Missing" ? "danger" : gap.classification === "Weak" ? "warning" : "success"}>
            {gap.classification}
          </Badge>
          <IntentBadge intent={gap.intent} />
        </div>
        <PriorityBadge band={priorityBand} score={priorityScore} />
      </div>
      <h4 style={{ margin: "0 0 8px", fontSize: "var(--text-base)" }}>{gap.topic}</h4>
      <div style={{ display: "grid", gap: 6, marginBottom: 10 }}>
        <div className="row between" style={{ fontSize: "var(--text-xs)" }}>
          <span className="muted">Target coverage</span>
          <span className="mono tabular">{(gap.target_coverage * 100).toFixed(0)}%</span>
        </div>
        <ProgressBar value={gap.target_coverage * 100} color="var(--brand-cyan)" label="Target coverage" />
        <div className="row between" style={{ fontSize: "var(--text-xs)" }}>
          <span className="muted">Competitor coverage</span>
          <span className="mono tabular">{(gap.competitor_coverage * 100).toFixed(0)}%</span>
        </div>
        <ProgressBar value={gap.competitor_coverage * 100} color="var(--brand-violet)" label="Competitor coverage" />
      </div>
      {whyItMatters && (
        <p className="muted" style={{ fontSize: "var(--text-xs)", margin: "0 0 10px" }}>
          {whyItMatters}
        </p>
      )}
      <div className="row between">
        {compUrl ? (
          <a href={compUrl} target="_blank" rel="noopener noreferrer" className="muted mono" style={{ fontSize: "var(--text-xs)" }}>
            {truncateText(compUrl, 40)}
          </a>
        ) : (
          <span className="muted" style={{ fontSize: "var(--text-xs)" }}>No competitor URL</span>
        )}
        <Button size="sm" variant="primary" onClick={() => onCreateBrief(gap.topic, gap.intent)}>
          <Sparkles size={13} /> Create brief
        </Button>
      </div>
    </Card>
  );
};

export const QualityGatePanel: React.FC<{
  gateResults: Record<string, { passed: boolean; [k: string]: unknown }>;
}> = ({ gateResults }) => {
  const entries = Object.entries(gateResults || {});
  if (entries.length === 0) return null;
  return (
    <div style={{ display: "grid", gap: 8 }}>
      {entries.map(([name, res]) => {
        const metric =
          res.value !== undefined
            ? `${(Number(res.value) * 100).toFixed(2)}%`
            : res.max_similarity !== undefined
            ? `sim ${Number(res.max_similarity).toFixed(2)}`
            : res.min_similarity !== undefined
            ? `sim ${Number(res.min_similarity).toFixed(2)}`
            : res.flagged_count !== undefined
            ? `${res.flagged_count} flagged`
            : "";
        return (
          <div
            key={name}
            className="row between"
            style={{
              padding: "8px 12px",
              borderRadius: "var(--radius-sm)",
              background: "var(--bg-raised)",
              border: `1px solid ${res.passed ? "rgba(34, 197, 94, 0.25)" : "rgba(239, 68, 68, 0.35)"}`,
            }}
          >
            <div className="row" style={{ gap: 8 }}>
              {res.passed ? (
                <CheckCircle2 size={16} style={{ color: "var(--color-success)" }} />
              ) : (
                <XCircle size={16} style={{ color: "var(--color-danger)" }} />
              )}
              <span style={{ fontSize: "var(--text-sm)", fontWeight: 500 }}>
                {name.replace(/_/g, " ")}
              </span>
            </div>
            <span className="mono tabular muted" style={{ fontSize: "var(--text-xs)" }}>
              {metric}
            </span>
          </div>
        );
      })}
    </div>
  );
};
