// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { RetentionPanel } from "./featurePanels";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("requires typed confirmation and submits the preview fingerprint", async () => {
  let payload: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "POST") payload = JSON.parse(String(options.body));
    return { ok: true, status: 200, json: async () => options?.method ? { deleted_events: 2 } : {
      before: "2026-01-01T00:00:00Z", events: 2, reviews: 1, incident_links: 1, incidents: 1,
      severity: { info: 0, warning: 1, critical: 1 }, invalid_timestamps: 0,
      oldest: null, newest: null, fingerprint: "abc",
    } };
  }));
  render(<RetentionPanel />);
  fireEvent.change(screen.getByLabelText("Before"), { target: { value: "2026-01-01T00:00" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview records" }));
  fireEvent.click(await screen.findByRole("button", { name: "Prepare deletion" }));
  const button = screen.getByRole("button", { name: "Delete records" }) as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Type DELETE to confirm"), { target: { value: "DELETE" } });
  fireEvent.click(button);
  await waitFor(() => expect(payload).toEqual({ before: "2026-01-01T00:00:00Z", fingerprint: "abc", confirmation: "DELETE" }));
  expect(await screen.findByText("Deleted 2 events.")).toBeTruthy();
});
