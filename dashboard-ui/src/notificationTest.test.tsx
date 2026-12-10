// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NotificationTest } from "./notificationTest";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); sessionStorage.clear(); });

it("asks for confirmation and queues a test using an ID", async () => {
  const calls: { request_id: string; confirm: boolean }[] = [];
  vi.stubGlobal("confirm", vi.fn(() => true));
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "POST") calls.push(JSON.parse(String(options.body)));
    const item = { id: calls[0]?.request_id || "test", status: "queued", reason: "", created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z" };
    return { ok: true, status: 200, json: async () => options?.method ? item : { mode: "live", available: true, items: calls.length ? [item] : [] } };
  }));
  render(<NotificationTest />);
  fireEvent.click(await screen.findByRole("button", { name: "Send test notification" }));
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(calls[0].confirm).toBe(true);
  expect(calls[0].request_id).toMatch(/^[0-9a-f]{32}$/);
  expect(await screen.findByText("Queued, awaiting an outcome")).toBeTruthy();
});
