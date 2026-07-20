// frontend/src/api.test.ts
import { describe, expect, it, vi, beforeEach } from "vitest";
import { api } from "./api";

describe("api client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("listItems fetches from /items and returns parsed JSON", async () => {
    const mockItems = [{ id: 1, vendor: "Netflix", amount: 15.99, type: "subscription", mode: "personal", source: "gmail", due_date: null, status: "active" }];
    global.fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => mockItems }) as unknown as typeof fetch;

    const items = await api.listItems("personal");

    expect(global.fetch).toHaveBeenCalledWith("http://localhost:8000/items?mode=personal", undefined);
    expect(items).toEqual(mockItems);
  });

  it("throws when the response is not ok", async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: false, status: 500 }) as unknown as typeof fetch;

    await expect(api.listItems()).rejects.toThrow("Request to /items failed with status 500");
  });

  it("approveCancel posts to the correct endpoint", async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "approved_cancel" }) }) as unknown as typeof fetch;

    const result = await api.approveCancel(42);

    expect(global.fetch).toHaveBeenCalledWith("http://localhost:8000/items/42/approve-cancel", { method: "POST" });
    expect(result).toEqual({ status: "approved_cancel" });
  });
});
