// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ReviewsPage } from "./reviews";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("saves an investigation note and moves the event to resolved", async () => {
  const event = { id: 1, timestamp: "2026-01-01T00:00:00Z", node_id: "hub", sensor: "rfid_auth", status: "card_denied", severity: "warning", confidence: null, message: "Card denied" };
  let resolved = false;
  const fetchMock = vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") {
      expect(JSON.parse(String(options.body))).toEqual({ state: "resolved", note: "Checked the door", revision: 0 });
      resolved = true;
      return { ok: true, status: 200, json: async () => ({ state: "resolved", note: "Checked the door", revision: 1, updated_at: "2026-01-01T00:01:00Z" }) };
    }
    return { ok: true, status: 200, json: async () => ({ items: resolved ? [] : [{ event, review: { state: "open", note: "", revision: 0, updated_at: null } }], counts: { open: resolved ? 0 : 1, resolved: resolved ? 1 : 0 }, next_cursor: null }) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><ReviewsPage /></MemoryRouter>);
  fireEvent.click(await screen.findByText("Card Denied"));
  fireEvent.change(screen.getByLabelText("Review status"), { target: { value: "resolved" } });
  fireEvent.change(screen.getByLabelText(/Investigation note/), { target: { value: "Checked the door" } });
  fireEvent.click(screen.getByRole("button", { name: "Save review" }));
  await waitFor(() => expect(screen.getByText("Review saved.")).toBeTruthy());
  expect(await screen.findByText(/No open warning or critical events/)).toBeTruthy();
});

it("keeps the draft visible when another session changed the review", async () => {
  const event = { id: 1, timestamp: "2026-01-01T00:00:00Z", node_id: "hub", sensor: "rfid_auth", status: "card_denied", severity: "warning", confidence: null, message: "Card denied" };
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => options?.method === "PATCH"
    ? { ok: false, status: 409, json: async () => ({ error: { message: "This review changed elsewhere. Refresh before saving." } }) }
    : { ok: true, status: 200, json: async () => ({ items: [{ event, review: { state: "open", note: "", revision: 0, updated_at: null } }], counts: { open: 1, resolved: 0 }, next_cursor: null }) }));
  render(<MemoryRouter><ReviewsPage /></MemoryRouter>);
  fireEvent.click(await screen.findByText("Card Denied"));
  const note = screen.getByLabelText(/Investigation note/) as HTMLTextAreaElement;
  fireEvent.change(note, { target: { value: "My draft" } });
  fireEvent.click(screen.getByRole("button", { name: "Save review" }));
  await screen.findByRole("alert");
  expect(screen.getByRole("alert").textContent).toContain("changed elsewhere");
  expect(note.value).toBe("My draft");
});

it("applies and clears review filters without sending unfinished edits", async () => {
  const fetchMock = vi.fn(async (_url: string, _options?: RequestInit) => ({ ok: true, status: 200, json: async () => ({ items: [], counts: { open: 0, resolved: 0 }, next_cursor: null }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><ReviewsPage /></MemoryRouter>);
  await screen.findByText(/No open warning or critical events/);
  fireEvent.change(screen.getByLabelText("Device"), { target: { value: "front & side" } });
  fireEvent.change(screen.getByLabelText("Severity"), { target: { value: "critical" } });
  expect(fetchMock).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  const params = new URLSearchParams(String(fetchMock.mock.calls[1][0]).split("?")[1]);
  expect(params.get("node_id")).toBe("front & side");
  expect(params.get("severity")).toBe("critical");
  expect(screen.getByText("Counts reflect the applied filters.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
  expect((screen.getByLabelText("Device") as HTMLInputElement).value).toBe("");
});
