// frontend/src/components/TransactionLog.tsx
import type { ApiTransaction } from "../api";

interface TransactionLogProps {
  transactions: ApiTransaction[];
}

export function TransactionLog({ transactions }: TransactionLogProps) {
  if (transactions.length === 0) {
    return <p className="text-ash">No transactions yet.</p>;
  }

  return (
    <table className="w-full border-collapse font-sans text-sm">
      <thead>
        <tr className="font-mono text-xs uppercase tracking-wide text-ash">
          <th className="pb-3 text-left">Prava txn</th>
          <th className="pb-3 text-left">Amount</th>
          <th className="pb-3 text-left">Status</th>
          <th className="pb-3 text-left">Spend limit remaining</th>
        </tr>
      </thead>
      <tbody>
        {transactions.map((txn) => (
          <tr key={txn.id} className="border-t border-white/10">
            <td className="py-3 font-mono text-xs text-ash">{txn.prava_txn_id}</td>
            <td className="font-tabular py-3 font-mono text-pure">${txn.amount.toFixed(2)}</td>
            <td className={`py-3 font-mono text-xs uppercase tracking-wide ${txn.status === "simulated" ? "font-medium text-cloud" : "text-ash"}`}>
              {txn.status === "simulated" ? "SIMULATED" : "Real (sandbox)"}
            </td>
            <td className="font-tabular py-3 font-mono text-ash">
              {txn.spend_limit_remaining !== null ? `$${txn.spend_limit_remaining.toFixed(2)}` : "—"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
