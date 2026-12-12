import React from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

const INTENT_COLORS: Record<string, string> = {
  informational: "var(--intent-informational)",
  commercial: "var(--intent-commercial)",
  transactional: "var(--intent-transactional)",
  navigational: "var(--intent-navigational)",
};

export const IntentDonutChart: React.FC<{ counts: Record<string, number> }> = ({ counts }) => {
  const data = Object.entries(counts)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name, value }));

  const total = data.reduce((s, d) => s + d.value, 0);
  if (total === 0) return null;

  return (
    <div>
      <div style={{ width: "100%", height: 220 }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius={56} outerRadius={84} paddingAngle={3}>
              {data.map((entry) => (
                <Cell key={entry.name} fill={INTENT_COLORS[entry.name] || "var(--brand-indigo)"} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-strong)",
                borderRadius: 8,
                color: "var(--text-primary)",
                fontSize: 12,
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="row" style={{ gap: 12, justifyContent: "center", marginTop: 6 }}>
        {data.map((d) => (
          <span key={d.name} className="row" style={{ gap: 6, fontSize: "var(--text-xs)" }}>
            <span style={{ width: 9, height: 9, borderRadius: 99, background: INTENT_COLORS[d.name] || "var(--brand-indigo)" }} />
            <span style={{ textTransform: "capitalize" }}>{d.name}</span>
            <span className="mono tabular muted">{Math.round((d.value / total) * 100)}%</span>
          </span>
        ))}
      </div>
      <p className="muted" style={{ fontSize: "var(--text-xs)", margin: "8px 0 0", textAlign: "center" }}>
        Summary: {total} classified keywords across {data.length} intent categories.
      </p>
    </div>
  );
};
