// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PlaybooksPage } from "./playbooks";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("creates a reusable playbook from task lines", async () => {
  let payload: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "POST") payload = JSON.parse(String(options.body));
    return { ok: true, status: 200, json: async () => options?.method ? { id: 1 } : { items: [] } };
  }));
  render(<MemoryRouter><PlaybooksPage /></MemoryRouter>);
  fireEvent.click(await screen.findByRole("button", { name: "New playbook" }));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Door response" } });
  fireEvent.change(screen.getByLabelText("Task steps, one per line"), { target: { value: "Check camera\nInspect lock" } });
  fireEvent.click(screen.getByRole("button", { name: "Save playbook" }));
  await waitFor(() => expect(payload).toEqual({ name: "Door response", description: "", steps: ["Check camera", "Inspect lock"], archived: false }));
  await screen.findByText("Playbook saved.");
});
