import { describe, expect, it } from "vitest";
import { mapFramePage } from "./frameContinuity";
import type { PagePlan, Page } from "../curated/page-plan";

const page = (n: number, ids: string[]): Page => ({
  n,
  role: "body",
  slack_px: 0,
  primitives: [],
  blocks: ids.map((item_id) => ({
    item_id,
    group_id: item_id,
    part: 1,
    of_parts: 1,
  })),
});
const plan = (...pages: Page[]) => ({ pages }) as PagePlan;

describe("frame continuity", () => {
  it("maps a story only when its identity identifies one destination page", () => {
    expect(
      mapFramePage(
        plan(page(1, ["a"])),
        0,
        plan(page(1, ["b"]), page(2, ["a"])),
      ),
    ).toBe(1);
  });
  it("refuses missing, mixed, and repeated story identities", () => {
    expect(mapFramePage(plan(page(1, [])), 0, plan(page(1, ["a"])))).toBeNull();
    expect(
      mapFramePage(plan(page(1, ["a", "b"])), 0, plan(page(1, ["a"]))),
    ).toBeNull();
    expect(
      mapFramePage(
        plan(page(1, ["a"])),
        0,
        plan(page(1, ["a"]), page(2, ["a"])),
      ),
    ).toBeNull();
  });
});
