import React from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CrawlHistoryEntry } from "../../types";

export const IssueTrendChart: React.FC<{ history: CrawlHistoryEntry[] }> = ({ history }) => {
  const data = [...history]
    .reverse()
    .map((h, i) => ({
      name: `Crawl ${i + 1}`,
      health: h.health_score ?? 0,
      fixed: h.verified_fixed_count,
    }));

  if (data.length === 0) return null;

  return (
    <div>
      <div style={{ width: "100%", height: 220 }}>
        <ResponsiveContainer>
          <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
            <defs>
              <linearGradient id="healthAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#6366f1" stopOpacity={0.45} />
                <stop offset="95%" stopColor="#6366f1" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
            <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={12} />
            <YAxis domain={[0, 100]} stroke="var(--text-muted)" fontSize={12} />
            <Tooltip
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                color: "var(--text-primary)",
                fontSize: 12,
              }}
            />
            <Area type="monotone" dataKey="health" stroke="#6366f1" strokeWidth={2} fill="url(#healthAreaGrad)" />
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <p className="muted" style={{ fontSize: "var(--text-xs)", margin: "6px 0 0" }}>
        Summary: Site health trend across {data.length} recorded crawls.
      </p>
    </div>
  );
};
