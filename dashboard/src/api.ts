const BASE = "/api";

export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type Category = "bug" | "security" | "maintainability" | "test-gap";
export type ReviewStatus = "pending" | "approved" | "rejected";

export interface Finding {
  file: string;
  line: number;
  severity: Severity;
  category: Category;
  title: string;
  detail: string;
}

export interface QueuedReview {
  id: string;
  owner: string;
  repo: string;
  pr_number: number;
  commit_sha: string;
  findings: Finding[];
  status: ReviewStatus;
  created_at: string;
  decided_at: string | null;
}

export interface SeverityCounts {
  critical: number;
  high: number;
  medium: number;
  low: number;
  info: number;
}

export interface Stats {
  total_reviews: number;
  pending: number;
  approved: number;
  rejected: number;
  severity_counts: SeverityCounts;
  health_score: number; // 0-100
  category_counts: Record<Category, number>;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

export const api = {
  reviews: () => req<QueuedReview[]>("/reviews"),
  review: (id: string) => req<QueuedReview>(`/reviews/${id}`),
  approve: (id: string) => req<{ status: ReviewStatus }>(`/reviews/${id}/approve`, { method: "POST" }),
  reject: (id: string) => req<{ status: ReviewStatus }>(`/reviews/${id}/reject`, { method: "POST" }),
  stats: () => req<Stats>("/stats"),
  health: () => req<{ status: string; version: string }>("/health"),
};
