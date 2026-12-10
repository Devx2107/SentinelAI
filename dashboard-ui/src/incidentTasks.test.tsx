// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { IncidentTasks } from "./incidentTasks";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("adds a task and sends its revision when marking it complete", async () => {
  let task: { id: number; description: string; completed: number; revision: number } | undefined;
  const requests: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "POST") task = { id: 1, description: "Review footage", completed: 0, revision: 1 };
    if (options?.method === "PATCH") {
      requests.push(JSON.parse(String(options.body)));
      task = { ...task!, completed: 1, revision: 2 };
    }
    return { ok: true, status: 200, json: async () => options?.method ? task : { tasks: task ? [task] : [] } };
  }));
  render(<IncidentTasks incidentId={1} />);
  await screen.findByText("No follow-up tasks yet.");
  fireEvent.change(screen.getByLabelText("New task"), { target: { value: "Review footage" } });
  fireEvent.click(screen.getByRole("button", { name: "Add task" }));
  const checkbox = await screen.findByRole("checkbox", { name: "Review footage" });
  await waitFor(() => expect(checkbox).not.toHaveProperty("disabled", true));
  fireEvent.click(checkbox);
  await waitFor(() => expect(requests).toEqual([{ completed: true, revision: 1 }]));
  await waitFor(() => expect((screen.getByRole("checkbox", { name: "Review footage" }) as HTMLInputElement).checked).toBe(true));
});

it("saves a due date using the task revision", async () => {
  const task = { id: 2, description: "Inspect door", completed: 0, revision: 3, due_at: null };
  let payload: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") payload = JSON.parse(String(options.body));
    return { ok: true, status: 200, json: async () => options?.method ? task : { tasks: [task] } };
  }));
  render(<IncidentTasks incidentId={1} />);
  fireEvent.change(await screen.findByLabelText("Due date for Inspect door"), { target: { value: "2026-12-10T12:30" } });
  fireEvent.click(screen.getByRole("button", { name: "Save due date" }));
  await waitFor(() => expect(payload).toEqual({ due_at: new Date("2026-12-10T12:30").toISOString(), revision: 3 }));
});
