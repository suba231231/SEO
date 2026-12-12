import React, { useState } from "react";
import { Plus, Sparkles, X } from "lucide-react";
import type { ClusterItem } from "../types";
import { ClusterMapChart } from "../components/charts/ClusterMapChart";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Tabs } from "../components/ui/Controls";
import { ClusterCard } from "../components/ui/DomainCards";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";

export const KeywordClustersPage: React.FC<{
  clusters: ClusterItem[];
  onExtractAndCluster: (seeds: string[]) => Promise<void>;
}> = ({ clusters, onExtractAndCluster }) => {
  const [seedInput, setSeedInput] = useState("");
  const [seeds, setSeeds] = useState<string[]>([]);
  const [viewMode, setViewMode] = useState<"grid" | "map">("grid");
  const [running, setRunning] = useState(false);

  const addSeed = () => {
    const clean = seedInput.trim();
    if (clean && !seeds.includes(clean)) {
      setSeeds((p) => [...p, clean]);
    }
    setSeedInput("");
  };

  const run = async () => {
    setRunning(true);
    try {
      const finalSeeds = seedInput.trim() ? [...seeds, seedInput.trim()] : seeds;
      setSeedInput("");
      setSeeds(finalSeeds);
      await onExtractAndCluster(finalSeeds);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Card>
        <div className="row between" style={{ marginBottom: 12 }}>
          <h2 style={{ margin: 0, fontSize: "var(--text-lg)" }}>Keyword Extraction &amp; Clustering</h2>
          <Tabs
            value={viewMode}
            onChange={(v) => setViewMode(v as "grid" | "map")}
            items={[
              { value: "grid", label: "Cluster Cards" },
              { value: "map", label: "Cluster Map" },
            ]}
          />
        </div>
        <div className="row" style={{ alignItems: "flex-end" }}>
          <div style={{ flex: 1, minWidth: 240 }}>
            <Input
              label="Add seed keyword"
              placeholder="Type a keyword and press Enter..."
              value={seedInput}
              onChange={(e) => setSeedInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addSeed();
                }
              }}
            />
          </div>
          <Button variant="secondary" onClick={addSeed}>
            <Plus size={14} /> Add tag
          </Button>
          <Button variant="primary" loading={running} onClick={run}>
            <Sparkles size={14} /> Extract &amp; Cluster
          </Button>
        </div>
        {seeds.length > 0 && (
          <div className="row" style={{ gap: 6, marginTop: 10 }}>
            {seeds.map((s) => (
              <Badge key={s} tone="brand">
                <span>{s}</span>
                <button
                  type="button"
                  aria-label={`Remove ${s}`}
                  onClick={() => setSeeds((p) => p.filter((x) => x !== s))}
                  style={{ background: "transparent", border: 0, color: "inherit", cursor: "pointer", padding: 0, display: "inline-flex" }}
                >
                  <X size={12} />
                </button>
              </Badge>
            ))}
          </div>
        )}
      </Card>

      {clusters.length === 0 ? (
        <EmptyState
          title="No keyword clusters yet"
          description="Add optional seed keywords and click Extract & Cluster to group topics and separate outliers."
          actionLabel="Extract & Cluster"
          onAction={run}
        />
      ) : viewMode === "map" ? (
        <Card>
          <h3 style={{ margin: "0 0 10px" }}>Cluster Cohesion &amp; Size Map</h3>
          <ClusterMapChart clusters={clusters} />
        </Card>
      ) : (
        <div className="grid-2">
          {clusters.map((c) => (
            <ClusterCard key={c.id} cluster={c} />
          ))}
        </div>
      )}
    </div>
  );
};
