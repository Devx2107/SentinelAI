// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { BackupPanel } from "./featurePanels";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("uploads a selected backup and shows inspection results", async () => {
  const fetchMock = vi.fn(async (_url: string, _options?: RequestInit) => ({ ok: true, status: 200, json: async () => ({
    integrity: "ok", compatible: true, missing_or_incompatible: [], counts: { events: 12 }, size_bytes: 1024,
  }) }));
  vi.stubGlobal("fetch", fetchMock);
  render(<BackupPanel mode="demo" />);
  const file = new File(["database"], "snapshot.sqlite3", { type: "application/octet-stream" });
  fireEvent.change(screen.getByLabelText("Backup file"), { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "Inspect backup" }));
  await screen.findByText("Required core table columns are present.");
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/backup/inspect", expect.objectContaining({ method: "POST", body: expect.any(FormData) })));
  expect(screen.getByText("events: 12")).toBeTruthy();
});
