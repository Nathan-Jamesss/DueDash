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
    return <p className="text-ash">No items yet.</p>;
  }

  return (
    <ul className="flex flex-col gap-3 p-0">
      {items.map((item) => {
        const flagged = item.status === "needs_attention" || item.status === "needs_review";
        return (
          <li key={item.id} className="list-none rounded-2xl bg-graphite p-6">
            <div className="flex items-baseline justify-between">
              <strong className="font-sans text-lg font-medium text-pure">{item.vendor}</strong>
              <span className="font-tabular font-mono text-lg text-pure">${item.amount.toFixed(2)}</span>
            </div>
            <div className="mt-1 flex items-center gap-2 font-mono text-xs text-ash">
              <span>{item.due_date ? `Due ${new Date(item.due_date).toLocaleDateString()}` : "No due date"}</span>
              <span aria-hidden>·</span>
              <span className={flagged ? "font-medium uppercase tracking-wide text-cloud" : "uppercase tracking-wide"}>
                {STATUS_LABELS[item.status] ?? item.status}
              </span>
              {item.source === "fixture" && (
                <>
                  <span aria-hidden>·</span>
                  <span className="uppercase tracking-wide text-fog">SEEDED DEMO</span>
                </>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
