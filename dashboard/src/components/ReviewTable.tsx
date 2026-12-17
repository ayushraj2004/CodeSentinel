import { CheckCircle, XCircle, Clock } from "lucide-react";
import type { QueuedReview } from "../api";

const STATUS_ICON = {
  pending: <Clock size={16} color="#f59e0b" />,
  approved: <CheckCircle size={16} color="#22c55e" />,
  rejected: <XCircle size={16} color="#ef4444" />,
};

interface Props {
  reviews: QueuedReview[];
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  selected: string | null;
  onSelect: (id: string) => void;
}

export function ReviewTable({ reviews, onApprove, onReject, selected, onSelect }: Props) {
  if (reviews.length === 0)
    return (
      <div className="card">
        <h2>Review Queue</h2>
        <p style={{ color: "#6b7280", marginTop: 12 }}>No reviews yet. Trigger a PR webhook to get started.</p>
      </div>
    );

  return (
    <div className="card">
      <h2>Review Queue</h2>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
        <thead>
          <tr style={{ borderBottom: "1px solid #e5e7eb", textAlign: "left" }}>
            <th style={{ padding: "6px 8px" }}>Repo / PR</th>
            <th style={{ padding: "6px 8px" }}>Findings</th>
            <th style={{ padding: "6px 8px" }}>Status</th>
            <th style={{ padding: "6px 8px" }}>Created</th>
            <th style={{ padding: "6px 8px" }}>Actions</th>
          </tr>
        </thead>
        <tbody>
          {reviews.map((r) => (
            <tr
              key={r.id}
              onClick={() => onSelect(r.id)}
              style={{
                borderBottom: "1px solid #f3f4f6",
                cursor: "pointer",
                background: selected === r.id ? "#eff6ff" : "transparent",
              }}
            >
              <td style={{ padding: "6px 8px" }}>
                <strong>{r.owner}/{r.repo}</strong> #{r.pr_number}
              </td>
              <td style={{ padding: "6px 8px" }}>{r.findings.length}</td>
              <td style={{ padding: "6px 8px", display: "flex", alignItems: "center", gap: 4 }}>
                {STATUS_ICON[r.status]} {r.status}
              </td>
              <td style={{ padding: "6px 8px" }}>{new Date(r.created_at).toLocaleString()}</td>
              <td style={{ padding: "6px 8px" }}>
                {r.status === "pending" && (
                  <span style={{ display: "flex", gap: 6 }}>
                    <button className="btn btn-approve" onClick={(e) => { e.stopPropagation(); onApprove(r.id); }}>
                      Approve
                    </button>
                    <button className="btn btn-reject" onClick={(e) => { e.stopPropagation(); onReject(r.id); }}>
                      Reject
                    </button>
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
