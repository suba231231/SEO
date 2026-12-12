import React, { useMemo, useState } from "react";
import { RefreshCw } from "lucide-react";
import type { Issue } from "../types";
import { truncateText } from "../utils/safe";
import { Badge, Tooltip } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Column, DataTable } from "../components/ui/DataTable";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { Drawer } from "../components/ui/Overlays";
import { PriorityBadge, SeverityBadge } from "../components/ui/PriorityBadge";
import { Select } from "../components/ui/Select";

export const IssuesPage: React.FC<{
  issues: Issue[];
  onUpdateStatus: (id: string, status: string) => Promise<void>;
  onReCrawlVerify: () => void;
}> = ({ issues, onUpdateStatus, onReCrawlVerify }) => {
  const [sevFilter, setSevFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Issue | null>(null);

  const counts = useMemo(() => {
    const c = { critical: 0, high: 0, medium: 0, low: 0 };
    for (const i of issues) {
      const k = i.severity.toLowerCase() as keyof typeof c;
      if (k in c) c[k] += 1;
    }
    return c;
  }, [issues]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return issues.filter(
      (i) =>
        (sevFilter === "all" || i.severity.toLowerCase() === sevFilter) &&
        (statusFilter === "all" || i.status === statusFilter) &&
        (!q || i.title.toLowerCase().includes(q) || i.check_id.toLowerCase().includes(q))
    );
  }, [issues, sevFilter, statusFilter, search]);

  const columns: Column<Issue>[] = [
    {
      key: "priority",
      header: "Priority",
      sortValue: (r) => r.priority_score,
      render: (r) => (
        <PriorityBadge band={r.priority_band} score={r.priority_score} breakdown={r.factor_breakdown} />
      ),
    },
    {
      key: "severity",
      header: "Severity",
      sortValue: (r) => r.severity,
      render: (r) => <SeverityBadge severity={r.severity} />,
    },
    {
      key: "title",
      header: "Issue",
      sortValue: (r) => r.title,
      render: (r) => (
        <div>
          <Tooltip content={r.title}>
            <strong style={{ fontSize: "var(--text-sm)" }}>{truncateText(r.title, 46)}</strong>
          </Tooltip>
          <div className="muted mono" style={{ fontSize: "var(--text-xs)" }}>{r.check_id}</div>
        </div>
      ),
    },
    {
      key: "urls",
      header: "URLs",
      sortValue: (r) => r.affected_urls.length,
      render: (r) => <span className="mono tabular">{r.affected_urls.length}</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (r) => (
        <div onClick={(e) => e.stopPropagation()}>
          <Select
            ariaLabel={`Status for ${r.title}`}
            value={r.status}
            onChange={(val) => onUpdateStatus(r.id, val)}
            options={[
              { value: "open", label: "Open" },
              { value: "in_progress", label: "In Progress" },
              { value: "fixed", label: "Fixed" },
              { value: "ignored", label: "Ignored" },
            ]}
          />
        </div>
      ),
    },
  ];

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card className="row between">
        <div className="row">
          <Badge tone="danger">Critical: {counts.critical}</Badge>
          <Badge tone="warning">High: {counts.high}</Badge>
          <Badge tone="info">Medium: {counts.medium}</Badge>
          <Badge tone="neutral">Low: {counts.low}</Badge>
        </div>
        <Button variant="secondary" size="sm" onClick={onReCrawlVerify}>
          <RefreshCw size={14} /> Verify by re-crawl
        </Button>
      </Card>

      <Card>
        <div className="row between" style={{ marginBottom: 14 }}>
          <div className="row" style={{ flex: 1 }}>
            <div style={{ minWidth: 220 }}>
              <Input aria-label="Search issues" placeholder="Search issues or check ID..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <Select
              ariaLabel="Filter severity"
              value={sevFilter}
              onChange={setSevFilter}
              options={[
                { value: "all", label: "All Severities" },
                { value: "critical", label: "Critical" },
                { value: "high", label: "High" },
                { value: "medium", label: "Medium" },
                { value: "low", label: "Low" },
              ]}
            />
            <Select
              ariaLabel="Filter status"
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { value: "all", label: "All Statuses" },
                { value: "open", label: "Open" },
                { value: "in_progress", label: "In Progress" },
                { value: "fixed", label: "Fixed" },
                { value: "verified_fixed", label: "Verified Fixed" },
                { value: "ignored", label: "Ignored" },
              ]}
            />
          </div>
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            title="No issues match your filters"
            description="Run a technical audit on a completed crawl or adjust your severity and status filters."
          />
        ) : (
          <DataTable
            rows={filtered}
            columns={columns}
            rowKey={(r) => r.id}
            onRowClick={(r) => setSelected(r)}
          />
        )}
      </Card>

      <Drawer open={Boolean(selected)} onClose={() => setSelected(null)} title={selected?.title || "Issue Details"}>
        {selected && (
          <div style={{ display: "grid", gap: 14 }}>
            <div className="row">
              <PriorityBadge band={selected.priority_band} score={selected.priority_score} breakdown={selected.factor_breakdown} />
              <SeverityBadge severity={selected.severity} />
              <Badge tone="neutral">{selected.status}</Badge>
            </div>
            <div>
              <h4 style={{ margin: "0 0 4px" }}>Why it matters</h4>
              <p className="muted" style={{ margin: 0, fontSize: "var(--text-sm)" }}>{selected.why_it_matters}</p>
            </div>
            <div>
              <h4 style={{ margin: "0 0 4px" }}>How to fix</h4>
              <p style={{ margin: 0, fontSize: "var(--text-sm)" }}>{selected.how_to_fix}</p>
            </div>
            <div>
              <h4 style={{ margin: "0 0 6px" }}>Affected URLs ({selected.affected_urls.length})</h4>
              <div style={{ display: "grid", gap: 4 }}>
                {selected.affected_urls.slice(0, 25).map((u) => (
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
