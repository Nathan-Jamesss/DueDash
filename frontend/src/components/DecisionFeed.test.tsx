// frontend/src/components/DecisionFeed.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DecisionFeed } from "./DecisionFeed";
import type { ApiDecision } from "../api";

describe("DecisionFeed", () => {
  it("shows an empty state when there are no decisions", () => {
    render(<DecisionFeed decisions={[]} />);
    expect(screen.getByText("No decisions yet.")).toBeInTheDocument();
  });

  it("renders verdict and reasoning for each decision", () => {
    const decision: ApiDecision = { id: 1, item_id: 1, verdict: "renew_now", reasoning: "due in 3 days, always renewed", amount: 15.99 };
    render(<DecisionFeed decisions={[decision]} />);
    expect(screen.getByText("renew now")).toBeInTheDocument();
    expect(screen.getByText("due in 3 days, always renewed")).toBeInTheDocument();
  });
});
