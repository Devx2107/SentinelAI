// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { HandoffsPage } from "./handoffs";

const time = "2026-12-01T00:00:00Z";
const item = { id: 1, title: "Evening", author: "Sam", notes: "Check the door", period: "7d", created_at: time,
  acknowledged_at: null, acknowledged_by: null, snapshot: {
    format_version: 1, generated_at: time, range: "7d", since: time, until: time,
    events: { total: 2, warning: 1, critical: 1 }, top_devices: [], open_reviews: 2,
    cases: { open: 1, closed: 0 }, tasks: { open: 1, overdue: 0 }, recent_cases: [],
  },
};
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("publishes a briefing, reads its saved snapshot and acknowledges it", async () => {
  let received = false;
  const fetchMock = vi.fn(async (url: string, init: RequestInit) => {
    if (url.endsWith("/acknowledge")) {
      expect(JSON.parse(String(init.body))).toEqual({ reader: "Jo" });
      received = true;
    }
    const result = received ? { ...item, acknowledged_at: time, acknowledged_by: "Jo" } : item;
    return { ok: true, status: 200, json: async () => result };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter initialEntries={["/digest/handoffs/new"]}><Routes>
    <Route path="/digest/handoffs/:id?" element={<HandoffsPage />} /></Routes></MemoryRouter>);
  for (const [label, value] of [["Briefing title", "Evening"], ["Prepared by", "Sam"],
    ["Notes for the next shift", "Check the door"], ["Activity period", "7d"]]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  fireEvent.click(screen.getByRole("button", { name: "Publish handoff" }));
  expect(await screen.findByText("Workload at handoff")).toBeTruthy();
  expect(JSON.parse(String(fetchMock.mock.calls[0][1].body))).toEqual({
    title: "Evening", author: "Sam", period: "7d", notes: "Check the door", request_id: expect.stringMatching(/^[a-f0-9]{32}$/),
  });
  fireEvent.change(screen.getByLabelText("Received by"), { target: { value: "Jo" } });
  fireEvent.click(screen.getByRole("button", { name: "Acknowledge handoff" }));
  expect(await screen.findByText(/Acknowledged by Jo/)).toBeTruthy();
});
