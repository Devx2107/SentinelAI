// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { DeviceHistory } from "./deviceHistory";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("shows transitions and loads earlier history", async () => {
  const fetchMock = vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => ({
    items: url.includes("cursor=")
      ? [{ id: 1, previous_status: null, status: "online", recorded_at: "2026-12-01T00:00:00Z" }]
      : [{ id: 2, previous_status: "online", status: "offline", recorded_at: "2026-12-01T01:00:00Z" }],
    next_cursor: url.includes("cursor=") ? null : 2,
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<DeviceHistory nodeId="front door" />);
  await screen.findByText("Online → Offline");
  fireEvent.click(screen.getByRole("button", { name: "Older status changes" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/devices/front%20door/status-history?cursor=2", expect.anything()));
  expect(await screen.findByText("First recorded: Online")).toBeTruthy();
});
