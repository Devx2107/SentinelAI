// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IncidentsPage } from "./incidents";
import { MemoryRouter } from "react-router-dom";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("adds related activity to the case draft", async () => {
  const event = { id: 42, timestamp: "2026-12-01T00:00:00Z", node_id: "porch", sensor: "motion", severity: "warning", status: "seen", message: "Movement", confidence: null };
  const incident = { id: 7, title: "Case", state: "open", note: "", revision: 2, updated_at: event.timestamp, events: [] };
  let patch: unknown;
  vi.stubGlobal("fetch", vi.fn(async (url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") patch = JSON.parse(String(options.body));
    const data = options?.method === "PATCH" ? { id: 7 } : url.includes("/related-events")
      ? { items: [event], anchors: 1, next_cursor: null } : url.endsWith("/tasks")
      ? { tasks: [] } : { incidents: [incident], total_matching: 1, next_cursor: null };
    return { ok: true, status: 200, json: async () => data };
  }));
  render(<MemoryRouter><IncidentsPage /></MemoryRouter>);
  fireEvent.click(await screen.findByRole("button", { name: /Case/ }));
  fireEvent.click(screen.getByRole("button", { name: "Explore related activity" }));
  fireEvent.click(await screen.findByRole("button", { name: "Link related event 42" }));
  fireEvent.click(screen.getByRole("button", { name: "Save case" }));
  await waitFor(() => expect(patch).toEqual({ title: "Case", state: "open", note: "", event_ids: [42], revision: 2 }));
});

it("downloads the saved report while keeping an unsaved draft visible", async () => {
  const incident = { id: 7, revision: 2, title: "Porch", state: "open", note: "", updated_at: "2026-12-01T00:00:00Z", events: [] };
  const report = { format_version: 1, incident, events: [], history: [] };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => ({
    ok: true, status: 200, json: async () => url.includes("/report") ? report : url.endsWith("/tasks") ? { tasks: [] } : { incidents: [incident], total_matching: 1, next_cursor: null },
  })));
  const create = vi.fn(() => "blob:report");
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: create, revokeObjectURL: vi.fn() }));
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  render(<MemoryRouter><IncidentsPage /></MemoryRouter>);
  fireEvent.click(await screen.findByRole("button", { name: /Porch/ }));
  fireEvent.change(screen.getByLabelText("Investigation notes"), { target: { value: "Unsaved" } });
  fireEvent.click(screen.getByRole("button", { name: "Download saved case report" }));
  await waitFor(() => expect(create).toHaveBeenCalledOnce());
  expect(click).toHaveBeenCalledOnce();
  expect(screen.getByText(/report contains the saved case/)).toBeTruthy();
  expect((screen.getByLabelText("Investigation notes") as HTMLTextAreaElement).value).toBe("Unsaved");
  click.mockRestore();
});

it("keeps linked events across searches and submits the edited case with its revision", async () => {
  const event = { id: 42, timestamp: "2026-12-01T00:00:00Z", node_id: "porch", sensor: "motion", severity: "warning", status: "motion", message: "Door activity", confidence: null };
  const incident = { id: 1, revision: 3, title: "Door investigation", state: "open", note: "", updated_at: event.timestamp, events: [{ ...event, id: 5 }] };
  let body: unknown;
  const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
    let data;
    if (options?.method === "PATCH") {
      body = JSON.parse(String(options.body));
      data = { id: 1 };
    } else if (url.endsWith("/tasks")) {
      data = { tasks: [] };
    } else if (url.includes("/events?")) {
      const events = url.includes("q=missing") ? [] : [event];
      data = { events, next_cursor: null, total_matching: events.length };
    } else {
      data = { incidents: [incident] };
    }
    return { ok: true, status: 200, json: async () => data };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><IncidentsPage /></MemoryRouter>);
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
