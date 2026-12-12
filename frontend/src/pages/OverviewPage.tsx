import React, { useState } from "react";
import { ArrowRight, CheckCircle2, Play, Wrench } from "lucide-react";
import type {
  ClusterItem,
  CrawlHistoryEntry,
  CrawlJob,
  GapSummary,
  Issue,
  KeywordItem,
  Project,
} from "../types";
import { IntentDonutChart } from "../components/charts/IntentDonutChart";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Drawer } from "../components/ui/Overlays";
import { PriorityBadge } from "../components/ui/PriorityBadge";
import { Skeleton } from "../components/ui/ProgressBar";
import { ScoreRing } from "../components/ui/ScoreRing";
import { StatCard } from "../components/ui/StatCard";
import { truncateText } from "../utils/safe";

export const OverviewPage: React.FC<{
  project: Project;
  crawls: CrawlJob[];
  issues: Issue[];
  keywords: KeywordItem[];
  clusters: ClusterItem[];
  gapSummary: GapSummary | null;
  history: CrawlHistoryEntry[];
  loading: boolean;
  onRunCrawl: () => void;
  onGoToCrawls: () => void;
}> = ({
  project,
  crawls,
  issues,
  keywords,
  clusters,
  gapSummary,
  history,
  loading,
  onRunCrawl,
  onGoToCrawls,
}) => {
  const [fixIssue, setFixIssue] = useState<Issue | null>(null);
  const latestCrawl = crawls[0] || null;
  const latestHealth = history[0]?.health_score ?? null;
  const prevHealth = history[1]?.health_score ?? null;
  const healthDelta =
    latestHealth !== null && prevHealth !== null
      ? Math.round(latestHealth - prevHealth)
      : null;

  const intentCounts: Record<string, number> = {};
  for (const k of keywords) intentCounts[k.intent] = (intentCounts[k.intent] || 0) + 1;

  if (loading && crawls.length === 0) {
    return (
      <div style={{ display: "grid", gap: 16 }}>
        <Skeleton height={88} />
        <div className="grid-4">
          <Skeleton height={110} /><Skeleton height={110} /><Skeleton height={110} /><Skeleton height={110} />
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Card variant="glass" className="row between">
        <div>
          <div className="row" style={{ gap: 10 }}>
            <h1 style={{ margin: 0, fontSize: "var(--text-xl)" }}>{project.name}</h1>
            <Badge tone="brand">{project.sites.length} site(s)</Badge>
          </div>
          <p className="muted" style={{ margin: "4px 0 0", fontSize: "var(--text-sm)" }}>
            {latestCrawl
              ? `Last crawl: ${new Date(latestCrawl.created_at).toLocaleString()} (${latestCrawl.pages_crawled} pages)`
              : "No crawls run yet — add a target site or run your first crawl."}
          </p>
        </div>
        <Button
          variant="primary"
          onClick={project.sites.length > 0 ? onRunCrawl : onGoToCrawls}
        >
          <Play size={15} /> {project.sites.length > 0 ? "Run crawl" : "Add target site"}
        </Button>
      </Card>

      <div className="grid-4">
        <StatCard
          label="Pages Crawled"
          value={latestCrawl?.pages_crawled ?? 0}
          sparkline={history.slice(0, 6).reverse().map((h) => h.pages_crawled)}
          subtitle="Latest target crawl"
        />
        <StatCard
          label="Open Issues"
          value={issues.filter((i) => i.status === "open").length}
          subtitle={`${issues.filter((i) => i.priority_band === "Critical").length} Critical`}
        />
        <StatCard
          label="Keyword Clusters"
          value={clusters.filter((c) => !c.is_outlier_bucket).length}
          subtitle={`${keywords.length} total keywords`}
        />
        <StatCard
          label="Gap Opportunities"
          value={gapSummary?.recommendations.length ?? 0}
          subtitle="Ranked by business impact"
        />
      </div>

      <div className="grid-2">
        <Card style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 20 }}>
          <div>
            <h3 style={{ margin: "0 0 6px" }}>Site Health Score</h3>
            <p className="muted" style={{ margin: "0 0 12px", fontSize: "var(--text-sm)", maxWidth: 260 }}>
              Weighted by issue severity and affected page share across your latest crawl.
            </p>
            {healthDelta !== null && (
              <Badge tone={healthDelta >= 0 ? "success" : "danger"}>
                {healthDelta >= 0 ? `+${healthDelta}` : healthDelta} pts vs previous crawl
              </Badge>
            )}
          </div>
          <ScoreRing score={latestHealth} />
        </Card>

        <Card>
          <h3 style={{ margin: "0 0 8px" }}>Search Intent Distribution</h3>
          {keywords.length === 0 ? (
            <EmptyState
              title="No keywords yet"
              description="Extract keywords from a crawl or import a GSC CSV to view intent distribution."
            />
          ) : (
            <IntentDonutChart counts={intentCounts} />
          )}
        </Card>
      </div>

      <div className="grid-2">
        <Card>
          <h3 style={{ margin: "0 0 12px" }}>Top Priority Actions</h3>
          {issues.length === 0 ? (
            <EmptyState
              title="No technical issues audited"
              description="Run a crawl and technical audit to surface prioritized fixes."
              actionLabel="Go to Crawl Jobs"
              onAction={onGoToCrawls}
            />
          ) : (
            <div style={{ display: "grid", gap: 10 }}>
              {issues.slice(0, 4).map((iss) => (
                <Card key={iss.id} variant="interactive" style={{ padding: 14 }}>
                  <div className="row between">
                    <div className="row" style={{ gap: 10 }}>
                      <PriorityBadge band={iss.priority_band} score={iss.priority_score} breakdown={iss.factor_breakdown} />
                      <strong style={{ fontSize: "var(--text-sm)" }}>{truncateText(iss.title, 48)}</strong>
                    </div>
                    <Button size="sm" variant="secondary" onClick={() => setFixIssue(iss)}>
                      <Wrench size={13} /> Fix guide
                    </Button>
                  </div>
                  <p className="muted" style={{ margin: "6px 0 0", fontSize: "var(--text-xs)" }}>
                    {iss.affected_urls.length} affected URL(s) · {iss.check_id}
                  </p>
                </Card>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <h3 style={{ margin: "0 0 12px" }}>Recent Activity</h3>
          {crawls.length === 0 ? (
            <EmptyState
              title="No activity recorded"
              description="Your crawl runs, audits, and verified fixes will appear here."
            />
          ) : (
            <div style={{ display: "grid", gap: 10 }}>
              {crawls.slice(0, 5).map((c) => (
                <div key={c.id} className="row between" style={{ padding: "8px 0", borderBottom: "1px solid var(--border-subtle)" }}>
                  <div className="row" style={{ gap: 8 }}>
                    <CheckCircle2 size={15} style={{ color: "var(--color-success)" }} />
                    <span style={{ fontSize: "var(--text-sm)" }}>
                      Crawl <code className="mono">{c.id.slice(0, 8)}</code> ({c.status})
                    </span>
                  </div>
                  <span className="muted tabular" style={{ fontSize: "var(--text-xs)" }}>
                    {c.pages_crawled} pages <ArrowRight size={11} />
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Drawer open={Boolean(fixIssue)} onClose={() => setFixIssue(null)} title={fixIssue?.title || "Fix Guide"}>
        {fixIssue && (
          <div style={{ display: "grid", gap: 14 }}>
            <PriorityBadge band={fixIssue.priority_band} score={fixIssue.priority_score} breakdown={fixIssue.factor_breakdown} />
            <div>
              <h4 style={{ margin: "0 0 4px" }}>Why it matters</h4>
              <p className="muted" style={{ margin: 0, fontSize: "var(--text-sm)" }}>{fixIssue.why_it_matters}</p>
            </div>
            <div>
              <h4 style={{ margin: "0 0 4px" }}>How to fix</h4>
              <p style={{ margin: 0, fontSize: "var(--text-sm)" }}>{fixIssue.how_to_fix}</p>
            </div>
            <div>
              <h4 style={{ margin: "0 0 6px" }}>Affected URLs ({fixIssue.affected_urls.length})</h4>
              <div style={{ display: "grid", gap: 4 }}>
                {fixIssue.affected_urls.slice(0, 20).map((u) => (
                  <code key={u} className="mono" style={{ fontSize: "var(--text-xs)", padding: "4px 8px", background: "var(--bg-raised)", borderRadius: 6 }}>
                    {u}
                  </code>
                ))}
              </div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
};
