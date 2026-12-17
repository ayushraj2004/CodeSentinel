import type { Stats } from "../api";

const COLOR = (score: number) =>
  score >= 80 ? "#22c55e" : score >= 50 ? "#f59e0b" : "#ef4444";

export function HealthScore({ stats }: { stats: Stats }) {
  const score = Math.round(stats.health_score);
  const color = COLOR(score);
  const r = 52;
  const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;

  return (
    <div className="card" style={{ textAlign: "center" }}>
      <h2>Repo Health Score</h2>
      <svg width={140} height={140} viewBox="0 0 140 140">
        <circle cx={70} cy={70} r={r} fill="none" stroke="#e5e7eb" strokeWidth={12} />
        <circle
          cx={70} cy={70} r={r} fill="none"
          stroke={color} strokeWidth={12}
          strokeDasharray={`${dash} ${circ}`}
          strokeLinecap="round"
          transform="rotate(-90 70 70)"
        />
        <text x={70} y={75} textAnchor="middle" fontSize={28} fontWeight={700} fill={color}>
          {score}
        </text>
      </svg>
      <div style={{ display: "flex", justifyContent: "center", gap: 16, marginTop: 8, fontSize: 13 }}>
        <span>✅ {stats.approved} approved</span>
        <span>⏳ {stats.pending} pending</span>
        <span>❌ {stats.rejected} rejected</span>
      </div>
    </div>
  );
}
