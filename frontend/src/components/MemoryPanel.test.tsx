// frontend/src/components/MemoryPanel.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MemoryPanel } from "./MemoryPanel";
import type { ApiMemory } from "../api";

describe("MemoryPanel", () => {
  it("shows an empty state when there are no memories", () => {
    render(<MemoryPanel memories={[]} />);
    expect(screen.getByText("The agent hasn't learned anything yet.")).toBeInTheDocument();
  });

  it("renders the kind label, scope, and content for each memory", () => {
    const memory: ApiMemory = { id: 1, kind: "preference", scope: "vercel", content: "user always keeps Vercel", weight: 1.3 };
    render(<MemoryPanel memories={[memory]} />);
    expect(screen.getByText(/Learned preference · vercel/)).toBeInTheDocument();
    expect(screen.getByText("user always keeps Vercel")).toBeInTheDocument();
  });
});
