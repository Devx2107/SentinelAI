// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DigestPage } from "./digest";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("shows workload and requests the selected activity period", async () => {
  const fetchMock = vi.fn(async (_url: string) => ({ ok: true, status: 200, json: async () => ({
    format_version: 1, generated_at: "2026-12-01T00:00:00Z", range: "24h",
    since: "2026-11-30T00:00:00Z", until: "2026-12-01T00:00:00Z",
    events: { total: 5, warning: 2, critical: 1 }, top_devices: [{ node_id: "front", count: 5 }],
    open_reviews: 3, cases: { open: 1, closed: 0 }, tasks: { open: 2, overdue: 1 }, recent_cases: [],
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><DigestPage /></MemoryRouter>);
  expect(await screen.findByText(/open warning and critical reviews/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /front/ }).getAttribute("href")).toContain("node_id=front");
  fireEvent.change(screen.getByLabelText("Activity period"), { target: { value: "7d" } });
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/operations-digest?range=7d", expect.anything()));
});
