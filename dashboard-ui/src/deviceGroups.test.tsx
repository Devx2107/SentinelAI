// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { DeviceGroupsPage } from "./deviceGroups";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("creates a group from selected fleet devices", async () => {
  const device = { node_id: "front", status: "online", effective_status: "online", last_seen: null,
    seconds_since_seen: null, capabilities: [], display_name: "Entrance", location: "Porch", events_24h: 0, attention_24h: 0 };
  let payload: unknown;
  vi.stubGlobal("fetch", vi.fn(async (url: string, options?: RequestInit) => {
    if (options?.method === "POST") payload = JSON.parse(String(options.body));
    const data = options?.method ? { id: 1 } : url.includes("/fleet-health")
      ? { generated_at: "2026-12-01T00:00:00Z", since: "2026-11-30T00:00:00Z",
          counts: { online: 1, offline: 0, stale: 0 }, devices: [device], transitions: [] }
      : { generated_at: "2026-12-01T00:00:00Z", groups: [] };
    return { ok: true, status: 200, json: async () => data };
  }));
  render(<MemoryRouter><DeviceGroupsPage /></MemoryRouter>);
  fireEvent.click(await screen.findByRole("button", { name: "New group" }));
  fireEvent.change(screen.getByLabelText("Group name"), { target: { value: "Outside" } });
  fireEvent.click(await screen.findByRole("checkbox", { name: /Entrance/ }));
  fireEvent.click(screen.getByRole("button", { name: "Save group" }));
  await waitFor(() => expect(payload).toEqual({ name: "Outside", description: "", archived: false, node_ids: ["front"] }));
  await screen.findByText("Group saved.");
});
