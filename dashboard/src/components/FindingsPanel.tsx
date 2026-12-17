import { useState } from "react";
import type { Finding, QueuedReview } from "../api";

const SEV_COLOR: Record<string, string> = {
  critical: "#dc2626", high: "#ea580c", medium: "#d97706", low: "#65a30d", info: "#6b7280",
};

function FindingRow({ f }: { f: Finding }) {
  const [open, setOpen] = useState(false);
  return (
    <div
      style={{ borderLeft: `3px solid ${SEV_COLOR[f.severity] ?? "#6b7280"}`, padding: "8px 12px", marginBottom: 6, background: "#f9fafb", borderRadius: "0 4px 4px 0", cursor: "pointer" }}
      onClick={() => setOpen((o) => !o)}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>
          <span style={{ fontWeight: 600, color: SEV_COLOR[f.severity] }}>[{f.severity.toUpperCase()}]</span>{" "}
          <span style={{ fontSize: 13 }}>{f.title}</span>
        </span>
        <span style={{ fontSize: 11, color: "#9ca3af" }}>{f.file}:{f.line}</span>
      </div>
      {open && <p style={{ marginTop: 6, fontSize: 12, color: "#374151" }}>{f.detail}</p>}
    </div>
  );
}

export function FindingsPanel({ review }: { review: QueuedReview }) {
  return (
    <div className="card">
      <h2>
        Findings — {review.owner}/{review.repo} #{review.pr_number}
      </h2>
      {review.findings.length === 0 ? (
        <p style={{ color: "#6b7280", marginTop: 12 }}>
          {review.status === "pending" ? "Review in progress…" : "No findings."}
        </p>
      ) : (
        review.findings.map((f, i) => <FindingRow key={i} f={f} />)
      )}
    </div>
  );
}
