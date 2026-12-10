// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IncidentTriage } from "./incidentTriage";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("saves classification with the current revision", async () => {
  let payload: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") payload = JSON.parse(String(options.body));
    return { ok: true, status: 200, json: async () => ({ priority: "unassigned", category: "", revision: 0, updated_at: null }) };
  }));
  render(<IncidentTriage incidentId={1} />);
  fireEvent.change(await screen.findByLabelText("Priority"), { target: { value: "high" } });
  fireEvent.change(screen.getByLabelText("Category"), { target: { value: "Access" } });
  fireEvent.click(screen.getByRole("button", { name: "Save classification" }));
  await waitFor(() => expect(payload).toEqual({ priority: "high", category: "Access", revision: 0 }));
});
