// frontend/src/components/StatsDashboard.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatsDashboard } from "./StatsDashboard";
import type { ApiStats } from "../api";

const stats: ApiStats = {
  spend_under_management: { personal: 15.99, team: 52.98, total: 68.97 },
  savings: 8.0,
  spend_by_category: { subscription: 15.99, domain: 12.98 },
  top_vendors: [{ vendor: "AWS", amount: 40.0 }],
  upcoming_renewals: [{ vendor: "Netflix", amount: 15.99, due_date: "2026-08-15T00:00:00" }],
};

describe("StatsDashboard", () => {
  it("renders total spend under management and its personal/team split", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByTestId("spend-total")).toHaveTextContent("$68.97");
    expect(screen.getByText(/Personal \$15\.99/)).toBeInTheDocument();
    expect(screen.getByText(/Team \$52\.98/)).toBeInTheDocument();
  });

  it("renders the savings total", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByTestId("savings-total")).toHaveTextContent("$8.00");
  });

  it("renders the upcoming renewals list", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByText(/Netflix — \$15\.99 on/)).toBeInTheDocument();
  });

  it("shows an empty state when there are no upcoming renewals", () => {
    render(<StatsDashboard stats={{ ...stats, upcoming_renewals: [] }} />);
    expect(screen.getByText("Nothing due in the next 30 days.")).toBeInTheDocument();
  });
});
