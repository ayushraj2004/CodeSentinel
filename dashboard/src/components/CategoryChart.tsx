import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, Legend } from "recharts";
import type { Stats } from "../api";

const COLORS: Record<string, string> = {
  bug: "#ef4444",
  security: "#f97316",
  maintainability: "#3b82f6",
  "test-gap": "#8b5cf6",
};

export function CategoryChart({ stats }: { stats: Stats }) {
  const data = Object.entries(stats.category_counts)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name, value }));

  if (data.length === 0)
    return (
      <div className="card">
        <h2>Findings by Category</h2>
        <p style={{ color: "#6b7280", marginTop: 16 }}>No findings yet.</p>
      </div>
    );

  return (
    <div className="card">
      <h2>Findings by Category</h2>
      <ResponsiveContainer width="100%" height={200}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={70} label>
            {data.map((entry) => (
              <Cell key={entry.name} fill={COLORS[entry.name] ?? "#6b7280"} />
            ))}
          </Pie>
          <Tooltip />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
