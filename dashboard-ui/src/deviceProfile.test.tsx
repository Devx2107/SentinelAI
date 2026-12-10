// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { DeviceProfile } from "./deviceProfile";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("keeps a profile draft when another session saves first", async () => {
  let patch: unknown;
  vi.stubGlobal("fetch", vi.fn(async (_url: string, options?: RequestInit) => {
    if (options?.method === "PATCH") {
      patch = JSON.parse(String(options.body));
      return { ok: false, status: 409, json: async () => ({ error: { message: "Profile changed elsewhere." } }) };
    }
    return { ok: true, status: 200, json: async () => ({ display_name: "", location: "", notes: "", revision: 0, updated_at: null }) };
  }));
  render(<DeviceProfile nodeId="node-1" />);
  fireEvent.change(await screen.findByLabelText("Location"), { target: { value: "Porch" } });
  fireEvent.click(screen.getByRole("button", { name: "Save device profile" }));
  await waitFor(() => expect(patch).toEqual({ display_name: "", location: "Porch", notes: "", revision: 0 }));
  expect(await screen.findByRole("alert")).toHaveProperty("textContent", "Profile changed elsewhere.");
  expect((screen.getByLabelText("Location") as HTMLInputElement).value).toBe("Porch");
});
