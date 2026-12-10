// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { NotificationsPage } from "./notifications";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("submits settings and can rerun the same simulation", async () => {
  const fetchMock = vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => url.includes("/notifications/tests") ? ({
    mode: "demo", available: false, items: [],
  }) : ({
    since: "2026-11-30T00:00:00Z", until: "2026-12-01T00:00:00Z", truncated: false, items: [],
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><NotificationsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Minimum severity"), { target: { value: "critical" } });
  fireEvent.change(screen.getByLabelText("Cooldown in seconds"), { target: { value: "15" } });
  fireEvent.click(screen.getByRole("button", { name: "Run simulation" }));
  await screen.findByText("No recorded events in the last 24 hours.");
  expect(fetchMock.mock.calls.some(call => String(call[0]).includes("severity=critical&cooldown=15"))).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Run simulation" }));
  await waitFor(() => expect(fetchMock.mock.calls.filter(call => String(call[0]).includes("/notifications/preview")).length).toBe(2));
});
