// frontend/src/components/TransactionLog.tsx
import type { ApiTransaction } from "../api";

interface TransactionLogProps {
  transactions: ApiTransaction[];
}

export function TransactionLog({ transactions }: TransactionLogProps) {
  if (transactions.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No transactions yet.</p>;
  }

  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr style={{ color: "var(--color-ash-gray)", fontSize: "var(--text-caption)", textTransform: "uppercase" }}>
          <th style={{ textAlign: "left" }}>Prava txn</th>
          <th style={{ textAlign: "left" }}>Amount</th>
          <th style={{ textAlign: "left" }}>Status</th>
          <th style={{ textAlign: "left" }}>Spend limit remaining</th>
        </tr>
      </thead>
      <tbody>
        {transactions.map((txn) => (
          <tr key={txn.id}>
            <td>{txn.prava_txn_id}</td>
            <td>${txn.amount.toFixed(2)}</td>
            <td className={txn.status === "simulated" ? "badge-attention" : ""}>
              {txn.status === "simulated" ? "SIMULATED" : "Real (sandbox)"}
            </td>
            <td>{txn.spend_limit_remaining !== null ? `$${txn.spend_limit_remaining.toFixed(2)}` : "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
