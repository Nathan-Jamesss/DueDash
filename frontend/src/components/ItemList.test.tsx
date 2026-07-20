// frontend/src/components/ItemList.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ItemList } from "./ItemList";
import type { ApiItem } from "../api";

const baseItem: ApiItem = {
  id: 1, vendor: "Netflix", amount: 15.99, type: "subscription", mode: "personal",
  source: "gmail", due_date: "2026-08-15T00:00:00", status: "active",
};

describe("ItemList", () => {
  it("shows an empty state when there are no items", () => {
    render(<ItemList items={[]} />);
    expect(screen.getByText("No items yet.")).toBeInTheDocument();
  });

  it("renders vendor, amount, and status for each item", () => {
    render(<ItemList items={[baseItem]} />);
    expect(screen.getByText("Netflix")).toBeInTheDocument();
    expect(screen.getByText("$15.99")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
  });

  it("marks fixture-sourced items as seeded demo data", () => {
    render(<ItemList items={[{ ...baseItem, source: "fixture" }]} />);
    expect(screen.getByText(/SEEDED DEMO/)).toBeInTheDocument();
  });
});
