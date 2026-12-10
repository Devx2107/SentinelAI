// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { WatchlistsPage } from "./watchlists";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("links matching events and saves edits with the watchlist revision", async () => {
  const item = { id: 1, name: "Front alerts", filters: { node_id: "front", sensor: "", severity: "warning", status: "", q: "" },
    period: "24h", enabled: true, revision: 2, updated_at: "2026-12-01T00:00:00Z", count: 3,
    since: "2026-11-30T00:00:00Z", until: "2026-12-01T00:00:00Z" };
  let patch: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") patch = JSON.parse(String(options.body));
    return { ok: true, status: 200, json: async () => options?.method ? { id: 1 } : { generated_at: item.until, items: [item] } };
  }));
  render(<MemoryRouter><WatchlistsPage /></MemoryRouter>);
  const link = await screen.findByRole("link", { name: "View matching events" });
  expect(new URLSearchParams(link.getAttribute("href")!.split("?")[1]).get("node_id")).toBe("front");
  fireEvent.click(screen.getByRole("button", { name: "Edit" }));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Front door" } });
  fireEvent.click(screen.getByRole("button", { name: "Save watchlist" }));
  await waitFor(() => expect(patch).toEqual({ name: "Front door", filters: item.filters, period: "24h", enabled: true, revision: 2 }));
});
