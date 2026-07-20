import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "./App";
import { api } from "./api";

vi.mock("./api", () => ({
  api: {
    listItems: vi.fn(),
    listDecisions: vi.fn(),
    listTransactions: vi.fn(),
    listMemory: vi.fn(),
    getStats: vi.fn(),
    runNow: vi.fn(),
    approveCancel: vi.fn(),
    dismissCancel: vi.fn(),
    preparePayment: vi.fn(),
    confirmPayment: vi.fn(),
  },
}));

const emptyStats = {
  spend_under_management: { personal: 0, team: 0, total: 0 },
  savings: 0,
  spend_by_category: {},
  top_vendors: [],
  upcoming_renewals: [],
};

describe("App", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    (api.listItems as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listDecisions as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listTransactions as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listMemory as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.getStats as ReturnType<typeof vi.fn>).mockResolvedValue(emptyStats);
    (api.runNow as ReturnType<typeof vi.fn>).mockResolvedValue({ ingested: 0, decisions_made: 0 });
  });

  it("loads items, decisions, transactions, memory, and stats on mount", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("personal"));
    expect(api.listDecisions).toHaveBeenCalled();
    expect(api.listTransactions).toHaveBeenCalled();
    expect(api.listMemory).toHaveBeenCalled();
    expect(api.getStats).toHaveBeenCalled();
  });

  it("re-fetches everything when Run Now is clicked", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByText("Run Now"));

    await waitFor(() => expect(api.runNow).toHaveBeenCalled());
    await waitFor(() => expect(api.listItems).toHaveBeenCalledTimes(2));
  });

  it("re-fetches items scoped to the new mode when the mode toggle changes", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("personal"));

    fireEvent.click(screen.getByRole("tab", { name: "Team" }));

    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("team"));
  });
});
