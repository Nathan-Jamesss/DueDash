const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

export interface ApiItem {
  id: number;
  vendor: string;
  amount: number;
  type: string;
  mode: "personal" | "team";
  source: string;
  due_date: string | null;
  status: string;
}

export interface ApiDecision {
  id: number;
  item_id: number;
  verdict: string;
  reasoning: string;
  amount: number;
}

export interface ApiTransaction {
  id: number;
  item_id: number;
  prava_txn_id: string;
  amount: number;
  status: string;
  spend_limit_remaining: number | null;
}

export interface ApiMemory {
  id: number;
  kind: string;
  scope: string;
  content: string;
  weight: number;
}

export interface ApiStats {
  spend_under_management: { personal: number; team: number; total: number };
  savings: number;
  spend_by_category: Record<string, number>;
  top_vendors: { vendor: string; amount: number }[];
  upcoming_renewals: { vendor: string; amount: number; due_date: string }[];
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listItems: (mode?: "personal" | "team") => request<ApiItem[]>(`/items${mode ? `?mode=${mode}` : ""}`),
  listDecisions: () => request<ApiDecision[]>("/decisions"),
  listTransactions: () => request<ApiTransaction[]>("/transactions"),
  listMemory: () => request<ApiMemory[]>("/memory"),
  getStats: () => request<ApiStats>("/stats"),
  approveCancel: (itemId: number) => request<{ status: string }>(`/items/${itemId}/approve-cancel`, { method: "POST" }),
  dismissCancel: (itemId: number) => request<{ status: string }>(`/items/${itemId}/dismiss-cancel`, { method: "POST" }),
  preparePayment: (itemId: number) => request<{ session_id: string; iframe_url: string }>(`/items/${itemId}/prepare-payment`, { method: "POST" }),
  confirmPayment: (itemId: number, pravaSessionId: string) =>
    request<{ prava_txn_id: string; amount: number; status: string }>(
      `/items/${itemId}/confirm-payment?prava_session_id=${encodeURIComponent(pravaSessionId)}`,
      { method: "POST" }
    ),
  runNow: () => request<{ ingested: number; decisions_made: number }>("/run-now", { method: "POST" }),
};
