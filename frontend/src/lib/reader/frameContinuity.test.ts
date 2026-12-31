import { describe, expect, it } from "vitest";
import { mapFramePage, mapFramePosition } from "./frameContinuity";
import type { ReaderPagePlan, ReaderPage } from "../curated/page-plan";

const page = (n: number, ids: string[]): ReaderPage => ({
  n,
  role: "body",
  primitives: [],
  blocks: ids.map((item_id) => ({
    item_id,
    group_id: item_id,
    part: 1,
    of_parts: 1,
  })),
});
const plan = (...pages: ReaderPage[]) => ({ pages }) as ReaderPagePlan;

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

  it("maps a multi-story page to the closest page carrying the most of its stories", () => {
    expect(
      mapFramePosition(
        plan(page(1, ["x"]), page(2, ["a", "b"]), page(3, ["y"])),
        1,
        plan(page(1, ["z"]), page(2, ["a"]), page(3, ["z"]), page(4, ["a", "b"])),
      ),
    ).toBe(3);
  });
  it("keeps a repeated story near the same proportional position", () => {
    expect(
      mapFramePosition(
        plan(page(1, ["x"]), page(2, ["y"]), page(3, ["a"])),
        2,
        plan(page(1, ["a"]), page(2, ["z"]), page(3, ["z"]), page(4, ["a"])),
      ),
    ).toBe(3);
  });
  it("falls back proportionally for a page with no shared story", () => {
    expect(
      mapFramePosition(plan(page(1, []), page(2, [])), 1, plan(page(1, ["a"]), page(2, ["b"]), page(3, ["c"]))),
    ).toBe(2);
  });
});
