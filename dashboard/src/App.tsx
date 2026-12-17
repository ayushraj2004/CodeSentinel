import { useCallback, useEffect, useState } from "react";
import { api, type QueuedReview, type Stats } from "./api";
import { CategoryChart } from "./components/CategoryChart";
import { FindingsPanel } from "./components/FindingsPanel";
import { HealthScore } from "./components/HealthScore";
import { ReviewTable } from "./components/ReviewTable";
import { RefreshCw } from "lucide-react";

const EMPTY_STATS: Stats = {
  total_reviews: 0, pending: 0, approved: 0, rejected: 0,
  health_score: 100,
  severity_counts: { critical: 0, high: 0, medium: 0, low: 0, info: 0 },
  category_counts: { bug: 0, security: 0, maintainability: 0, "test-gap": 0 },
};

export default function App() {
  const [reviews, setReviews] = useState<QueuedReview[]>([]);
  const [stats, setStats] = useState<Stats>(EMPTY_STATS);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [r, s] = await Promise.all([api.reviews(), api.stats()]);
      setReviews(r);
      setStats(s);
      setError(null);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 10_000);
    return () => clearInterval(id);
  }, [refresh]);

  const handleApprove = async (id: string) => {
    await api.approve(id);
    refresh();
  };
  const handleReject = async (id: string) => {
    await api.reject(id);
    refresh();
  };

  const selectedReview = reviews.find((r) => r.id === selected) ?? null;

  return (
    <div style={{ minHeight: "100vh", background: "#f3f4f6", padding: "24px 32px" }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 24 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22, fontWeight: 700 }}>🛡️ CodeSentinel</h1>
          <p style={{ margin: 0, color: "#6b7280", fontSize: 13 }}>Local-first multi-agent code reviewer</p>
        </div>
        <button className="btn" onClick={refresh} disabled={loading} style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <RefreshCw size={14} className={loading ? "spin" : ""} /> Refresh
        </button>
      </div>

      {error && (
        <div style={{ background: "#fee2e2", color: "#991b1b", padding: "10px 16px", borderRadius: 6, marginBottom: 16, fontSize: 13 }}>
          ⚠️ Cannot reach API: {error}. Make sure <code>codesentinel serve</code> is running.
        </div>
      )}

      {/* Top row: health + charts */}
      <div style={{ display: "grid", gridTemplateColumns: "220px 1fr 1fr", gap: 16, marginBottom: 16 }}>
        <HealthScore stats={stats} />
        <SeverityChartWrapper stats={stats} />
        <CategoryChart stats={stats} />
      </div>

      {/* Review queue */}
      <ReviewTable
        reviews={reviews}
        onApprove={handleApprove}
        onReject={handleReject}
        selected={selected}
        onSelect={setSelected}
      />

      {/* Findings panel */}
      {selectedReview && (
        <div style={{ marginTop: 16 }}>
          <FindingsPanel review={selectedReview} />
        </div>
      )}
    </div>
  );
}

// Lazy import to avoid circular — inline wrapper
import { SeverityChart } from "./components/SeverityChart";
function SeverityChartWrapper({ stats }: { stats: Stats }) {
  return <SeverityChart stats={stats} />;
}
