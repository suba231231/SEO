import React from "react";
import { ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import type { ClusterItem } from "../../types";

export const ClusterMapChart: React.FC<{ clusters: ClusterItem[] }> = ({ clusters }) => {
  const data = clusters.map((c, idx) => ({
    name: c.label,
    cohesion: Math.round(c.cohesion_score * 100),
    size: c.members.length,
    index: idx + 1,
  }));

  if (data.length === 0) return null;

  return (
    <div>
      <div style={{ width: "100%", height: 260 }}>
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 10, right: 16, left: -12, bottom: 10 }}>
            <XAxis type="number" dataKey="index" name="Cluster" stroke="var(--text-muted)" fontSize={12} />
            <YAxis type="number" dataKey="cohesion" name="Cohesion %" domain={[0, 100]} stroke="var(--text-muted)" fontSize={12} />
            <ZAxis type="number" dataKey="size" range={[80, 460]} name="Keywords" />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                color: "var(--text-primary)",
                fontSize: 12,
              }}
            />
            <Scatter data={data} fill="var(--brand-cyan)" />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="muted" style={{ fontSize: "var(--text-xs)", margin: "6px 0 0" }}>
        Summary: {data.length} keyword clusters plotted by cohesion (%) and member count.
      </p>
    </div>
  );
};
