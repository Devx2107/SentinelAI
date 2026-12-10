// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { TasksPage } from "./tasks";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("filters the queue and completes a task with its revision", async () => {
  const task = { id: 8, incident_id: 4, incident_title: "Porch", incident_state: "open",
    description: "Check camera", completed: 0, revision: 2, created_at: "2026-12-01T00:00:00Z" };
  let completed = false;
  let patch: unknown;
  const fetchMock = vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") { patch = JSON.parse(String(options.body)); completed = true; }
    return { ok: true, status: 200, json: async () => options?.method
      ? { ...task, completed: 1, revision: 3 }
      : { items: completed ? [] : [task], counts: { open: completed ? 0 : 1, completed: completed ? 1 : 0 }, next_cursor: null } };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter><TasksPage /></MemoryRouter>);
  await screen.findByRole("checkbox", { name: /Check camera/ });
  expect(screen.getByRole("link", { name: "Porch" }).getAttribute("href")).toBe("/incidents?incident=4");
  fireEvent.change(screen.getByLabelText("Search task or case"), { target: { value: "camera" } });
  fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
  await waitFor(() => expect(fetchMock.mock.calls.some(call => String(call[0]).includes("q=camera"))).toBe(true));
  await waitFor(() => expect((screen.getByRole("checkbox", { name: /Check camera/ }) as HTMLInputElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("checkbox", { name: /Check camera/ }));
  await waitFor(() => expect(patch).toEqual({ completed: true, revision: 2 }));
  await screen.findByText("No matching tasks.");
});
