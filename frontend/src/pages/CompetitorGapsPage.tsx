import React, { useState } from "react";
import { GitCompare } from "lucide-react";
import type { CrawlJob, GapSummary } from "../types";
import { CoverageBarChart } from "../components/charts/CoverageBarChart";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { GapCard } from "../components/ui/DomainCards";
import { EmptyState } from "../components/ui/EmptyState";
import { Select } from "../components/ui/Select";

export const CompetitorGapsPage: React.FC<{
  crawls: CrawlJob[];
  targetCrawlId: string;
  compCrawlId: string;
  setTargetCrawlId: (v: string) => void;
  setCompCrawlId: (v: string) => void;
  gapSummary: GapSummary | null;
  onAnalyze: () => Promise<void>;
  onCreateBriefFromGap: (topic: string, intent: string) => void;
}> = ({
  crawls,
  targetCrawlId,
  compCrawlId,
  setTargetCrawlId,
  setCompCrawlId,
  gapSummary,
  onAnalyze,
  onCreateBriefFromGap,
}) => {
  const [running, setRunning] = useState(false);

  const run = async () => {
    setRunning(true);
    try {
      await onAnalyze();
    } finally {
      setRunning(false);
    }
  };

  const crawlOptions = crawls.map((c) => ({
    value: c.id,
    label: `Crawl ${c.id.slice(0, 8)} (${c.pages_crawled} pages)`,
  }));

  const allGaps = gapSummary ? Object.values(gapSummary.gaps_by_intent).flat() : [];
  const recByTopic = new Map(
    (gapSummary?.recommendations || []).map((r) => [r.proposed_title.toLowerCase(), r])
  );

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card>
        <div className="row between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>Competitor Content Gap Analysis</h2>
            <p className="muted" style={{ margin: "4px 0 0", fontSize: "var(--text-xs)" }}>
              {gapSummary?.disclaimer || "Measures on-site content coverage across crawled public pages, not actual search rankings."}
            </p>
          </div>
          <Badge tone="info">Threshold: {gapSummary?.gap_threshold ?? 0.15}</Badge>
        </div>

        <div className="row" style={{ alignItems: "flex-end" }}>
          <Select
            label="Target Crawl"
            value={targetCrawlId}
            onChange={setTargetCrawlId}
            options={crawlOptions}
            placeholder="Select target crawl..."
          />
          <Select
            label="Competitor Crawl"
            value={compCrawlId}
            onChange={setCompCrawlId}
            options={crawlOptions}
            placeholder="Select competitor crawl..."
          />
          <Button
            variant="primary"
            loading={running}
            disabled={!targetCrawlId || !compCrawlId}
            onClick={run}
          >
            <GitCompare size={15} /> Analyze Gaps
          </Button>
        </div>
      </Card>

      {!gapSummary || allGaps.length === 0 ? (
        <EmptyState
          title="No competitor gap analysis yet"
          description="Select a completed target crawl and competitor crawl above to compare topical coverage."
        />
      ) : (
        <>
          <Card>
            <h3 style={{ margin: "0 0 10px" }}>Side-by-Side Coverage Comparison</h3>
            <CoverageBarChart gaps={allGaps} />
          </Card>

          {Object.entries(gapSummary.gaps_by_intent).map(([intent, items]) => (
            <div key={intent} style={{ display: "grid", gap: 10 }}>
              <h3 style={{ margin: 0, textTransform: "capitalize" }}>{intent} Gaps ({items.length})</h3>
              <div className="grid-2">
                {items.map((g) => {
                  const rec = recByTopic.get(g.topic.toLowerCase());
                  return (
                    <GapCard
                      key={g.id}
                      gap={g}
                      priorityScore={rec?.priority_score ?? 50}
                      priorityBand={rec?.priority_band ?? "Medium"}
                      whyItMatters={rec?.why_it_matters}
                      onCreateBrief={onCreateBriefFromGap}
                    />
                  );
                })}
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
};
