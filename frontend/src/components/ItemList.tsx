// frontend/src/components/ItemList.tsx
import type { ApiItem } from "../api";

interface ItemListProps {
  items: ApiItem[];
}

const STATUS_LABELS: Record<string, string> = {
  active: "Active",
  needs_review: "Needs review",
  needs_attention: "Needs attention",
  pending_payment: "Pending payment",
  awaiting_passkey: "Awaiting approval",
  cancel_candidate: "Cancel candidate",
  approved_cancel: "Cancelled",
  renewed: "Renewed",
  topped_up: "Topped up",
};

export function ItemList({ items }: ItemListProps) {
  if (items.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No items yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {items.map((item) => (
        <li key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <strong>{item.vendor}</strong>
            <span>${item.amount.toFixed(2)}</span>
          </div>
          <div style={{ color: "var(--color-ash-gray)", fontSize: "var(--text-caption)" }}>
            {item.due_date ? `Due ${new Date(item.due_date).toLocaleDateString()}` : "No due date"}
            {" · "}
            <span className={item.status === "needs_attention" || item.status === "needs_review" ? "badge-attention" : ""}>
              {STATUS_LABELS[item.status] ?? item.status}
            </span>
            {item.source === "fixture" && <span className="badge-attention"> · SEEDED DEMO</span>}
          </div>
        </li>
      ))}
    </ul>
  );
}
