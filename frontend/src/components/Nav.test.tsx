import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Nav } from "./Nav";

describe("Nav", () => {
  it("renders the DueDash wordmark and both mode tabs", () => {
    render(<Nav mode="personal" onModeChange={() => {}} />);
    expect(screen.getByText("DueDash")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Personal" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Team" })).toHaveAttribute("aria-selected", "false");
  });

  it("calls onModeChange with 'team' when the Team tab is clicked", () => {
    const onModeChange = vi.fn();
    render(<Nav mode="personal" onModeChange={onModeChange} />);
    fireEvent.click(screen.getByRole("tab", { name: "Team" }));
    expect(onModeChange).toHaveBeenCalledWith("team");
  });
});
