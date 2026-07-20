// frontend/src/components/TransactionLog.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TransactionLog } from "./TransactionLog";
import type { ApiTransaction } from "../api";

describe("TransactionLog", () => {
  it("shows an empty state with no transactions", () => {
    render(<TransactionLog transactions={[]} />);
    expect(screen.getByText("No transactions yet.")).toBeInTheDocument();
  });

  it("labels a real sandbox transaction distinctly from a simulated one", () => {
    const txns: ApiTransaction[] = [
      { id: 1, item_id: 1, prava_txn_id: "sess_real", amount: 12.98, status: "real", spend_limit_remaining: 87.02 },
      { id: 2, item_id: 2, prava_txn_id: "sess_sim", amount: 5.0, status: "simulated", spend_limit_remaining: null },
    ];
    render(<TransactionLog transactions={txns} />);
    expect(screen.getByText("Real (sandbox)")).toBeInTheDocument();
    expect(screen.getByText("SIMULATED")).toBeInTheDocument();
    expect(screen.getByText("$87.02")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
