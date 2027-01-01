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
  it("keeps a story part across a round-trip when both frames repeat the story", () => {
    const story = "story-roundtrip";
    const withStory = (count: number, at: number[]) =>
      plan(...Array.from({ length: count }, (_, i) => page(i + 1, at.includes(i) ? [story] : [`story-${i}`])));
    const a4 = withStory(32, [12, 13]);
    const phone = withStory(57, [23, 24]);
    expect(mapFramePosition(a4, 12, phone)).toBe(23);
    expect(mapFramePosition(phone, 23, a4)).toBe(12);
    expect(mapFramePosition(a4, 13, phone)).toBe(24);
    expect(mapFramePosition(phone, 24, a4)).toBe(13);
  });
  it("maps the real blind edition A4 and phone story run to the same part", () => {
    const target = "884984c7-8a09-41fe-8321-304d5951ff22";
    const editionItem = "255c9082-e065-493d-92f9-1602e85707a7";
    type Shape = {
      section?: string;
      text: string[];
      pictures: string[];
      blocks: boolean;
    };
    const shaped = (n: number, shape: Shape): ReaderPage => ({
      n,
      role: "body",
      ...(shape.section ? { section: shape.section } : {}),
      primitives: [
        ...shape.text.map((item_id, index) => ({
          type: "text" as const,
          role: "body" as const,
          item_id,
          group_id: "body:" + (index + 1),
          x_px: 0,
          y_px: index * 24,
          w_px: 100,
          h_px: 20,
          lines: [{ text: item_id + ":" + n, width_px: 100 }],
        })),
        ...shape.pictures.map((item_id, index) => ({
          type: "picture" as const,
          role: "picture" as const,
          item_id,
          group_id: "exhibit:story",
          x_px: 0,
          y_px: 100 + index * 80,
          w_px: 100,
          h_px: 80,
        })),
      ] as ReaderPage["primitives"],
      blocks: shape.blocks
        ? [{ item_id: editionItem, group_id: "body:" + n, part: 1, of_parts: 1 }]
        : [],
    });
    const blind = (frame: "a4" | "phone") => {
      const count = frame === "a4" ? 32 : 57;
      const textPages = frame === "a4" ? [13, 14] : [24, 25, 26];
      const morePages = frame === "a4" ? [27] : [47];
      const picturePages = frame === "a4" ? [] : [23];
      const editionTextPages = frame === "a4" ? [1, 3, 4, 26] : [1, 3, 4, 5, 6, 43];
      const blockPages = frame === "a4"
        ? [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17]
        : [3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 25, 26, 28, 29, 30, 31, 32, 33];
      return plan(...Array.from({ length: count }, (_, i) => {
        const n = i + 1;
        return shaped(n, {
          section: morePages.includes(n) ? "more" : undefined,
          text: [
            ...(textPages.includes(n) || morePages.includes(n) ? [target] : []),
            ...(editionTextPages.includes(n) ? [editionItem] : []),
          ],
          pictures: picturePages.includes(n) ? [target] : [],
          blocks: blockPages.includes(n),
        });
      }));
    };
    const a4 = blind("a4");
    const phone = blind("phone");
    expect(mapFramePosition(a4, 12, phone)).toBe(23);
    expect(mapFramePosition(phone, 23, a4)).toBe(12);
    expect(mapFramePosition(a4, 13, phone)).toBe(24);
    expect(mapFramePosition(phone, 24, a4)).toBe(13);
    expect(mapFramePosition(phone, 25, a4)).toBe(13);
  });
  it("keeps a multi-story page exact across the A4 and phone frames", () => {
    const stories = ["m1", "m2", "m3", "m4", "m5"];
    const withStories = (count: number, at: number) =>
      plan(...Array.from({ length: count }, (_, i) => page(i + 1, i === at ? stories : [`story-${i}`])));
    const a4 = withStories(32, 17);
    const phone = withStories(57, 33);
    expect(mapFramePosition(a4, 17, phone)).toBe(33);
    expect(mapFramePosition(phone, 33, a4)).toBe(17);
  });
});
