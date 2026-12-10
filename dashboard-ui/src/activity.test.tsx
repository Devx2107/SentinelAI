// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ActivityPage } from "./activity";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("switches ranges and links device activity to the matching timeline", async () => {
  const fetchMock = vi.fn(async () => ({
    ok: true, status: 200, json: async () => ({
      since: "2026-11-24T00:00:00Z", until: "2026-12-01T00:00:00Z", total: 2,
      severity: [{ severity: "warning", count: 2 }], devices: [{ node_id: "front door", count: 2 }],
      sensors: [{ sensor: "motion", count: 2 }], trend: [{ bucket: "2026-11-30", count: 2 }],
    }),
  }));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><ActivityPage /></MemoryRouter>);
  const device = await screen.findByRole("link", { name: /front door/ });
  const params = new URLSearchParams(device.getAttribute("href")!.split("?")[1]);
  expect(params.get("node_id")).toBe("front door");
  expect(params.get("until")).toBe("2026-12-01T00:00:00Z");
  fireEvent.change(screen.getByLabelText("Time range"), { target: { value: "7d" } });
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/activity-analysis?range=7d", expect.anything()));
});
