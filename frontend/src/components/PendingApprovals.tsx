// frontend/src/components/PendingApprovals.tsx
import { useState } from "react";
import type { ApiItem } from "../api";
import { api } from "../api";

interface PendingApprovalsProps {
  items: ApiItem[];
  onResolved: () => void;
}

export function PendingApprovals({ items, onResolved }: PendingApprovalsProps) {
  const [pravaSessionByItem, setPravaSessionByItem] = useState<Record<number, string>>({});

  const cancelCandidates = items.filter((item) => item.status === "cancel_candidate");
  const paymentCandidates = items.filter((item) => item.status === "pending_payment" || item.status === "awaiting_passkey");

  async function handleApproveCancel(itemId: number) {
    await api.approveCancel(itemId);
    onResolved();
  }

  async function handleDismissCancel(itemId: number) {
    await api.dismissCancel(itemId);
    onResolved();
  }

  async function handleStartPayment(itemId: number) {
    const { session_id, iframe_url } = await api.preparePayment(itemId);
    setPravaSessionByItem((prev) => ({ ...prev, [itemId]: session_id }));
    window.open(iframe_url, "_blank", "noopener,noreferrer");
  }

  async function handleConfirmPayment(itemId: number) {
    const sessionId = pravaSessionByItem[itemId];
    if (!sessionId) return;
    await api.confirmPayment(itemId, sessionId);
    onResolved();
  }

  if (cancelCandidates.length === 0 && paymentCandidates.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>Nothing pending approval.</p>;
  }

  return (
    <div>
      {cancelCandidates.map((item) => (
        <div key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <p>Cancel {item.vendor} (${item.amount.toFixed(2)})?</p>
          <button className="btn-primary" onClick={() => handleApproveCancel(item.id)}>Approve cancel</button>
          <button onClick={() => handleDismissCancel(item.id)}>Keep it</button>
        </div>
      ))}
      {paymentCandidates.map((item) => (
        <div key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <p>Pay {item.vendor} (${item.amount.toFixed(2)}) via Prava?</p>
          {!pravaSessionByItem[item.id] ? (
            <button className="btn-primary" onClick={() => handleStartPayment(item.id)}>Approve with passkey</button>
          ) : (
            <button className="btn-primary" onClick={() => handleConfirmPayment(item.id)}>I've completed the passkey approval</button>
          )}
        </div>
      ))}
    </div>
  );
}
