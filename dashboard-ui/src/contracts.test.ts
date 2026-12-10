import { it, expect } from "vitest";
import fixtures from "./api/schema/fixtures.json";
import { responseContract, validateContract } from "./api/contracts";
it("accepts the same Python-generated API fixtures for every response", () => {
  for (const [name, value] of Object.entries(fixtures))
    expect(validateContract(value, name), name).toBe(true);
});
it("validates device history without changing a device named status-history", () => {
  expect(responseContract("/devices/status-history")).toBe("deviceDetail");
  expect(responseContract("/devices/node/status-history")).toBe("deviceStatusHistory");
  expect(validateContract({ items: [{ id: 1, previous_status: null, status: "online", recorded_at: "2026-12-01" }], next_cursor: null }, "deviceStatusHistory")).toBe(true);
  expect(validateContract({ items: [], next_cursor: "1" }, "deviceStatusHistory")).toBe(false);
});
it("rejects contract drift and numeric strings", () => {
  expect(
    validateContract({ ...fixtures.events, total_matching: "800" }, "events"),
  ).toBe(false);
  expect(
    validateContract({ ...fixtures.system, secret: "oops" }, "system"),
  ).toBe(false);
  expect(validateContract({ ...fixtures.card, active: 1 }, "card")).toBe(false);
});
