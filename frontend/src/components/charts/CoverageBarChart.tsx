import React from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { GapResult } from "../../types";

export const CoverageBarChart: React.FC<{ gaps: GapResult[] }> = ({ gaps }) => {
  const data = gaps.slice(0, 8).map((g) => ({
    topic: g.topic.length > 22 ? `${g.topic.slice(0, 20)}…` : g.topic,
    Target: Math.round(g.target_coverage * 100),
    Competitor: Math.round(g.competitor_coverage * 100),
  }));

  if (data.length === 0) return null;

  return (
    <div>
      <div style={{ width: "100%", height: 260 }}>
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ top: 6, right: 16, left: 24, bottom: 6 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
            <XAxis type="number" domain={[0, 100]} stroke="var(--text-muted)" fontSize={12} />
            <YAxis type="category" dataKey="topic" width={140} stroke="var(--text-muted)" fontSize={11} />
            <Tooltip
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                color: "var(--text-primary)",
                fontSize: 12,
              }}
            />
            <Legend />
            <Bar dataKey="Target" fill="#22d3ee" radius={[0, 4, 4, 0]} />
            <Bar dataKey="Competitor" fill="#8b5cf6" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="muted" style={{ fontSize: "var(--text-xs)", margin: "6px 0 0" }}>
        Summary: Side-by-side on-site topic coverage (%) for top {data.length} topics (not search rankings).
      </p>
    </div>
  );
};
