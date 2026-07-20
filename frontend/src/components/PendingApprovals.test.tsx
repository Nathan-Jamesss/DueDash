// frontend/src/components/PendingApprovals.test.tsx
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { PendingApprovals } from "./PendingApprovals";
import { api } from "../api";
import type { ApiItem } from "../api";

vi.mock("../api", () => ({
  api: {
    approveCancel: vi.fn(),
    dismissCancel: vi.fn(),
    preparePayment: vi.fn(),
    confirmPayment: vi.fn(),
  },
}));

const cancelItem: ApiItem = {
  id: 1, vendor: "Notion", amount: 8.0, type: "subscription", mode: "personal",
  source: "gmail", due_date: null, status: "cancel_candidate",
};

const paymentItem: ApiItem = {
  id: 2, vendor: "Namecheap (demo)", amount: 12.98, type: "domain", mode: "team",
  source: "fixture", due_date: null, status: "pending_payment",
};

describe("PendingApprovals", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    (window.open as unknown) = vi.fn();
  });

  it("shows the empty state when nothing is pending", () => {
    render(<PendingApprovals items={[]} onResolved={() => {}} />);
    expect(screen.getByText("Nothing pending approval.")).toBeInTheDocument();
  });

  it("calls approveCancel and onResolved when Approve cancel is clicked", async () => {
    const onResolved = vi.fn();
    (api.approveCancel as ReturnType<typeof vi.fn>).mockResolvedValue({ status: "approved_cancel" });
    render(<PendingApprovals items={[cancelItem]} onResolved={onResolved} />);

    fireEvent.click(screen.getByText("Approve cancel"));

    await waitFor(() => expect(api.approveCancel).toHaveBeenCalledWith(1));
    expect(onResolved).toHaveBeenCalled();
  });

  it("prepares payment and opens the Prava iframe URL on 'Approve with passkey'", async () => {
    (api.preparePayment as ReturnType<typeof vi.fn>).mockResolvedValue({
      session_id: "sess_abc", iframe_url: "https://sandbox.collect.prava.space/sess_abc",
    });
    render(<PendingApprovals items={[paymentItem]} onResolved={() => {}} />);

    fireEvent.click(screen.getByText("Approve with passkey"));

    await waitFor(() => expect(api.preparePayment).toHaveBeenCalledWith(2));
    expect(window.open).toHaveBeenCalledWith("https://sandbox.collect.prava.space/sess_abc", "_blank", "noopener,noreferrer");
    expect(await screen.findByText("I've completed the passkey approval")).toBeInTheDocument();
  });
});
