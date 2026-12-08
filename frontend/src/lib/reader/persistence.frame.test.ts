import { expect, it, vi } from "vitest";
import { readPosition, savePosition } from "./persistence";

it("retains positions independently for each curated frame", () => {
  const entries: Record<string, string> = {};
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => entries[key] ?? null,
    setItem: (key: string, value: string) => {
      entries[key] = value;
    },
  });
  savePosition("edition", 3, "phone");
  savePosition("edition", 2, "a4");
  expect(readPosition("edition", 10, "phone")).toBe(3);
  expect(readPosition("edition", 10, "a4")).toBe(2);
  expect(readPosition("edition", 10, null)).toBeNull();
  vi.unstubAllGlobals();
});
