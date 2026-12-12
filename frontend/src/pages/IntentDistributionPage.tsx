import React, { useMemo, useState } from "react";
import type { KeywordItem } from "../types";
import { IntentDonutChart } from "../components/charts/IntentDonutChart";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { Column, DataTable } from "../components/ui/DataTable";
import { EmptyState } from "../components/ui/EmptyState";
import { IntentBadge } from "../components/ui/PriorityBadge";
import { ProgressBar } from "../components/ui/ProgressBar";
import { Select } from "../components/ui/Select";

export const IntentDistributionPage: React.FC<{
  keywords: KeywordItem[];
  onGoToClusters: () => void;
}> = ({ keywords, onGoToClusters }) => {
  const [intentFilter, setIntentFilter] = useState("all");

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const k of keywords) c[k.intent] = (c[k.intent] || 0) + 1;
    return c;
  }, [keywords]);

  const filtered = useMemo(
    () => keywords.filter((k) => intentFilter === "all" || k.intent === intentFilter),
    [keywords, intentFilter]
  );

  const columns: Column<KeywordItem>[] = [
    {
      key: "phrase",
      header: "Keyword",
      sortValue: (r) => r.phrase,
      render: (r) => <strong style={{ fontSize: "var(--text-sm)" }}>{r.phrase}</strong>,
    },
    {
      key: "intent",
      header: "Intent",
      sortValue: (r) => r.intent,
      render: (r) => <IntentBadge intent={r.intent} />,
    },
    {
      key: "confidence",
      header: "Confidence",
      sortValue: (r) => r.intent_confidence,
      render: (r) => (
        <div style={{ minWidth: 130 }}>
          <div className="row between" style={{ fontSize: "var(--text-xs)", marginBottom: 4 }}>
            <span className="mono tabular">{Math.round(r.intent_confidence * 100)}%</span>
            {r.needs_review && <Badge tone="warning">Needs review</Badge>}
          </div>
          <ProgressBar value={r.intent_confidence * 100} label="Intent confidence" />
        </div>
      ),
    },
    {
      key: "impressions",
      header: "Impressions",
      render: (r) => <span className="mono tabular muted">{r.impressions_display}</span>,
    },
    {
      key: "reason",
      header: "Classification Reason",
      render: (r) => <span className="muted" style={{ fontSize: "var(--text-xs)" }}>{r.intent_reason}</span>,
    },
  ];

  if (keywords.length === 0) {
    return (
      <EmptyState
        title="No classified keywords yet"
        description="Extract keywords from a crawl or import a GSC CSV in Keyword Clusters first."
        actionLabel="Go to Keyword Clusters"
        onAction={onGoToClusters}
      />
    );
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card>
        <h2 style={{ margin: "0 0 12px", fontSize: "var(--text-lg)" }}>Search Intent Breakdown</h2>
        <IntentDonutChart counts={counts} />
      </Card>

      <Card>
        <div className="row between" style={{ marginBottom: 14 }}>
          <h3 style={{ margin: 0 }}>Classified Keywords</h3>
          <Select
            ariaLabel="Filter by intent"
            value={intentFilter}
            onChange={setIntentFilter}
            options={[
              { value: "all", label: "All Intents" },
              { value: "informational", label: "Informational" },
              { value: "commercial", label: "Commercial" },
              { value: "transactional", label: "Transactional" },
              { value: "navigational", label: "Navigational" },
            ]}
          />
        </div>
        <DataTable rows={filtered} columns={columns} rowKey={(r) => r.id} />
      </Card>
    </div>
  );
};
