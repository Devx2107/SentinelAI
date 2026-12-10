// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IncidentActivity } from "./incidentActivity";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("shows activity and loads older entries", async () => {
  const fetchMock = vi.fn(async (url: string) => ({ ok: true, status: 200, json: async () => ({
    items: url.includes("cursor=")
      ? [{ id: 1, kind: "case_created", created_at: "2026-12-01T00:00:00Z", details: { state: "open", event_count: 0 } }]
      : [{ id: 2, kind: "task_created", created_at: "2026-12-01T00:00:00Z", details: { description: "Check lock" } }],
    next_cursor: url.includes("cursor=") ? null : 2,
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<IncidentActivity incidentId={7} />);
  await screen.findByText("Task added · Check lock");
  fireEvent.click(screen.getByRole("button", { name: "Older activity" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/incidents/7/activity?cursor=2", expect.anything()));
  expect(await screen.findByText(/Case created/)).toBeTruthy();
});
