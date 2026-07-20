// frontend/src/components/PendingApprovals.tsx
import { useState } from "react";
import type { ApiItem } from "../api";
import { api } from "../api";

interface PendingApprovalsProps {
  items: ApiItem[];
  onResolved: () => void;
}

const primaryBtn = "rounded-lg bg-pure px-5 py-3 font-sans text-base font-medium text-void transition-transform duration-200 active:scale-[0.98]";
const ghostBtn = "rounded-lg border border-white/30 px-5 py-3 font-sans text-base text-pure transition-colors duration-200 hover:bg-white/10";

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
    return <p className="text-ash">Nothing pending approval.</p>;
  }

  return (
    <div className="flex flex-col gap-4">
      {cancelCandidates.map((item) => (
        <div key={item.id} className="rounded-2xl bg-graphite p-6">
          <p className="font-sans text-lg font-light text-pure">
            Cancel {item.vendor} (${item.amount.toFixed(2)})?
          </p>
          <div className="mt-4 flex gap-3">
            <button className={primaryBtn} onClick={() => handleApproveCancel(item.id)}>
              Approve cancel
            </button>
            <button className={ghostBtn} onClick={() => handleDismissCancel(item.id)}>
              Keep it
            </button>
          </div>
        </div>
      ))}
      {paymentCandidates.map((item) => (
        <div key={item.id} className="rounded-[30px] bg-iris-gleam p-8">
          <p className="font-display text-3xl leading-tight text-pure">
            Pay {item.vendor} (${item.amount.toFixed(2)}) via Prava?
          </p>
          <div className="mt-6">
            {!pravaSessionByItem[item.id] ? (
              <button className={primaryBtn} onClick={() => handleStartPayment(item.id)}>
                Approve with passkey
              </button>
            ) : (
              <button className={primaryBtn} onClick={() => handleConfirmPayment(item.id)}>
                I've completed the passkey approval
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
