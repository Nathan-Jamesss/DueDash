// frontend/src/components/PendingApprovals.tsx
import { useState } from "react";
import { motion } from "framer-motion";
import type { ApiItem } from "../api";
import { api } from "../api";
import { listContainer, listItem, springHover } from "../motion";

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
    <motion.div className="flex flex-col gap-4" initial="hidden" animate="visible" variants={listContainer}>
      {cancelCandidates.map((item) => (
        <motion.div key={item.id} variants={listItem} className="chrome-surface rounded-2xl p-6">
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
        </motion.div>
      ))}
      {paymentCandidates.map((item) => (
        // The money-moving moment — DueDash's stand-in for DESIGN.md's tilted
        // phone-mockup module (no app to render here, so the tilt + glow
        // apply to the actual hero interaction instead). style={perspective}
        // on the wrapper is required for the child's rotateX/rotateY to read
        // as real depth rather than a flat skew.
        <div key={item.id} style={{ perspective: 1200 }}>
          <motion.div
            variants={listItem}
            initial={{ opacity: 0, y: 12, rotateX: 8, rotateY: -6 }}
            animate={{ opacity: 1, y: 0, rotateX: 8, rotateY: -6 }}
            whileHover={{ rotateX: 0, rotateY: 0, scale: 1.015 }}
            transition={springHover}
            className="glow-iris rounded-[30px] bg-iris-gleam p-8"
          >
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
          </motion.div>
        </div>
      ))}
    </motion.div>
  );
}
