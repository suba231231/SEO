import React, { useState } from "react";
import { Download } from "lucide-react";
import type { CrawlHistoryEntry } from "../types";
import { IssueTrendChart } from "../components/charts/IssueTrendChart";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Select } from "../components/ui/Select";

export const HistoryExportsPage: React.FC<{
  projectId: string;
  history: CrawlHistoryEntry[];
}> = ({ projectId, history }) => {
  const [leftId, setLeftId] = useState(history[0]?.crawl_job_id || "");
  const [rightId, setRightId] = useState(history[1]?.crawl_job_id || "");

  const left = history.find((h) => h.crawl_job_id === leftId) || history[0];
  const right = history.find((h) => h.crawl_job_id === rightId) || history[1];
  const opts = history.map((h) => ({
    value: h.crawl_job_id,
    label: `Crawl ${h.crawl_job_id.slice(0, 8)} (${new Date(h.created_at).toLocaleDateString()})`,
  }));

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card className="row between">
        <div>
          <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>Crawl History &amp; Reports</h2>
          <p className="muted" style={{ margin: "4px 0 0", fontSize: "var(--text-xs)" }}>
            Compare crawls over time and export sanitized CSV, escaped HTML, or network-isolated PDF reports.
          </p>
        </div>
        <div className="row">
          <a className="ui-btn ui-btn-secondary" href={`/api/v1/projects/${projectId}/export/csv`}>
            <Download size={14} /> CSV
          </a>
          <a className="ui-btn ui-btn-secondary" href={`/api/v1/projects/${projectId}/export/html`}>
            <Download size={14} /> HTML
          </a>
          <a className="ui-btn ui-btn-primary" href={`/api/v1/projects/${projectId}/export/pdf`}>
            <Download size={14} /> PDF
          </a>
        </div>
      </Card>

      {history.length === 0 ? (
        <EmptyState
          title="No crawl history recorded"
          description="Run at least one crawl and technical audit to track site health over time."
        />
      ) : (
        <>
          <Card>
            <h3 style={{ margin: "0 0 10px" }}>Site Health Trend</h3>
            <IssueTrendChart history={history} />
          </Card>

          {history.length >= 2 && left && right && (
            <Card>
              <h3 style={{ margin: "0 0 12px" }}>Side-by-Side Crawl Comparison</h3>
              <div className="grid-2">
                <div>
                  <Select label="Baseline Crawl" value={left.crawl_job_id} onChange={setLeftId} options={opts} />
                  <div style={{ marginTop: 10, display: "grid", gap: 6, fontSize: "var(--text-sm)" }}>
                    <div>Health Score: <strong className="mono tabular">{left.health_score ?? "--"}/100</strong></div>
                    <div>Pages Crawled: <strong className="mono tabular">{left.pages_crawled}</strong></div>
                    <div>Verified Fixed: <Badge tone="success">{left.verified_fixed_count}</Badge></div>
                  </div>
                </div>
                <div>
                  <Select label="Comparison Crawl" value={right.crawl_job_id} onChange={setRightId} options={opts} />
                  <div style={{ marginTop: 10, display: "grid", gap: 6, fontSize: "var(--text-sm)" }}>
                    <div>Health Score: <strong className="mono tabular">{right.health_score ?? "--"}/100</strong></div>
                    <div>Pages Crawled: <strong className="mono tabular">{right.pages_crawled}</strong></div>
                    <div>Verified Fixed: <Badge tone="success">{right.verified_fixed_count}</Badge></div>
                  </div>
                </div>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
