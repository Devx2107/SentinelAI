// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NotificationDelivery } from "./notificationDelivery";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("shows outcomes and pages through delivery history", async () => {
  const fetchMock = vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => ({
    mode: "live",
    items: url.includes("cursor=")
      ? [{ id: 1, status: "failed", reason: "rejected", recorded_at: "2026-12-01T00:00:00Z" }]
      : [{ id: 2, status: "delivered", reason: "accepted", recorded_at: "2026-12-01T01:00:00Z" }],
    next_cursor: url.includes("cursor=") ? null : 2,
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<NotificationDelivery />);
  await screen.findByText("Telegram accepted the message");
  fireEvent.click(screen.getByRole("button", { name: "Older outcomes" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/notifications/delivery?cursor=2", expect.anything()));
  expect(await screen.findByText("Telegram rejected the message")).toBeTruthy();
});
