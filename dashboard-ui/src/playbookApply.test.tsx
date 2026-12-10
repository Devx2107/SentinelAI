// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PlaybookApply } from "./playbookApply";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); sessionStorage.clear(); });

it("reuses the application ID after a failed request", async () => {
  const book = { id: 1, name: "Door", description: "", steps: ["Check lock"], archived: false, revision: 2, updated_at: "2026-12-01T00:00:00Z" };
  const requests: { request_id: string }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "POST") {
      requests.push(JSON.parse(String(options.body)));
      if (requests.length === 1) return { ok: false, status: 503, json: async () => ({ error: { message: "Retry" } }) };
      return { ok: true, status: 200, json: async () => ({ task_ids: [1], replayed: true }) };
    }
    return { ok: true, status: 200, json: async () => ({ items: [book] }) };
  }));
  const saved = vi.fn();
  render(<MemoryRouter><PlaybookApply incidentId={1} saved={saved} /></MemoryRouter>);
  fireEvent.change(await screen.findByLabelText("Playbook"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Add playbook tasks" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Add playbook tasks" }));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  expect(requests).toHaveLength(2);
  expect(requests[0].request_id).toBe(requests[1].request_id);
});
