// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IncidentsPage } from "./incidents";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("keeps linked events across searches and submits the edited case with its revision", async () => {
  const event = { id: 42, timestamp: "2026-12-01T00:00:00Z", node_id: "porch", sensor: "motion", severity: "warning", status: "motion", message: "Door activity", confidence: null };
  const incident = { id: 1, revision: 3, title: "Door investigation", state: "open", note: "", updated_at: event.timestamp, events: [{ ...event, id: 5 }] };
  let body: unknown;
  const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
    let data;
    if (options?.method === "PATCH") {
      body = JSON.parse(String(options.body));
      data = { id: 1 };
    } else if (url.includes("/events?")) {
      const events = url.includes("q=missing") ? [] : [event];
      data = { events, next_cursor: null, total_matching: events.length };
    } else {
      data = { incidents: [incident] };
    }
    return { ok: true, status: 200, json: async () => data };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<IncidentsPage />);
  fireEvent.click(await screen.findByRole("button", { name: /Door investigation/ }));
  fireEvent.click(screen.getByRole("button", { name: "Find events" }));
  fireEvent.click(await screen.findByRole("button", { name: "Link event 42" }));
  fireEvent.change(screen.getByLabelText("Message contains"), { target: { value: "missing" } });
  fireEvent.click(screen.getByRole("button", { name: "Search events" }));
  await screen.findByText("0 matching events");
  fireEvent.click(screen.getByRole("button", { name: "Remove event 5" }));
  fireEvent.change(screen.getByLabelText("Investigation notes"), { target: { value: "Checked porch" } });
  fireEvent.click(screen.getByRole("button", { name: "Save case" }));
  await waitFor(() => expect(body).toEqual({ title: incident.title, state: "open", note: "Checked porch", revision: 3, event_ids: [42] }));
  await screen.findByText("Incident saved.");
});
