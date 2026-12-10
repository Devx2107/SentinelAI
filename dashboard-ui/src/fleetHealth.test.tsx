// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DevicesPage } from "./pages";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("filters the fleet by health and retains links to device details", async () => {
  const device = (node_id: string, status: string) => ({ node_id, status, effective_status: status,
    last_seen: "2026-12-01T00:00:00Z", seconds_since_seen: 10, capabilities: [], display_name: "", location: "", events_24h: 1, attention_24h: 1 });
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, json: async () => ({
    generated_at: "2026-12-01T00:00:00Z", since: "2026-11-30T00:00:00Z", counts: { online: 1, stale: 0, offline: 1 },
    devices: [device("front", "online"), { ...device("back", "offline"), location: "Porch" }], transitions: [],
  }) })));
  render(<MemoryRouter><DevicesPage revision={0} events={[]} /></MemoryRouter>);
  await screen.findByText("front");
  fireEvent.change(screen.getByLabelText("Device status"), { target: { value: "offline" } });
  expect(screen.queryByText("front")).toBeNull();
  expect(screen.getByText("back")).toBeTruthy();
  expect(screen.getByRole("link", { name: /back/i }).getAttribute("href")).toBe("/devices/back");
  fireEvent.change(screen.getByLabelText("Find device, name or location"), { target: { value: "porch" } });
  expect(screen.getByText("back")).toBeTruthy();
});
