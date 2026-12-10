// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { SearchPage } from "./search";
import { IncidentsPage } from "./incidents";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("opens an incident found by its note directly from search", async () => {
  const incident = { id: 42, title: "Old case", state: "open", note: "Porch", revision: 2,
    updated_at: "2026-12-01T00:00:00Z", events: [] };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const data = url.includes("/search?") ? {
      query: "porch", events: [], devices: [], incidents: [incident],
      events_more: false, devices_more: false, incidents_more: false,
    } : url.endsWith("/incidents/42") ? incident : url.endsWith("/tasks") ? { tasks: [] } : { incidents: [], total_matching: 0, next_cursor: null };
    return { ok: true, status: 200, json: async () => data };
  }));
  render(<MemoryRouter initialEntries={["/search?q=porch"]}><Routes>
    <Route path="/search" element={<SearchPage />} /><Route path="/incidents" element={<IncidentsPage />} />
  </Routes></MemoryRouter>);
  fireEvent.click(await screen.findByRole("link", { name: /Old case/ }));
  expect(await screen.findByRole("heading", { name: "Old case" })).toBeTruthy();
  expect((screen.getByLabelText("Investigation notes") as HTMLTextAreaElement).value).toBe("Porch");
});
