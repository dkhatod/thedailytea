import { render } from "svelte/server";
import { describe, expect, it } from "vitest";
import Sheet from "./Sheet.svelte";
import Page from "../curated/Page.svelte";
import { frameOf, type PagePlan } from "../curated/page-plan";
import { PLACED } from "../server/fixtures";
import type { DrawnPage } from "../layout/page";

const plan: PagePlan = {
  schema_version: "1",
  edition_id: "edition",
  frame_id: "a4",
  palette: {
    paper: "#fff",
    stock: "#fff",
    ink: "#000",
    soft: "#777",
    accent: "#000",
    chalk: "#fff",
  },
  pages: [
    {
      n: 1,
      role: "body",
      slack_px: 0,
      primitives: [
        {
          type: "text",
          role: "title",
          item_id: "story",
          x_px: 0,
          y_px: 0,
          w_px: 200,
          h_px: 30,
          lines: [{ text: "A story", width_px: 80 }],
        },
        {
          type: "text",
          role: "heading",
          x_px: 0,
          y_px: 40,
          w_px: 200,
          h_px: 30,
          lines: [{ text: "Section", width_px: 60 }],
        },
      ],
    },
  ],
};
const page = { key: "P1", sectionKey: "front" } as DrawnPage;
const edition = {
  ...PLACED,
  pagePlan: plan,
  items: [{ ...PLACED.items[0], itemId: "story" }],
};

describe("curated article controls", () => {
  it("exposes a named button on an active reader sheet only", () => {
    const body = render(Sheet, {
      props: { page, edition, width: 794, height: 1123, interactive: true },
    }).body;
    expect(body).toMatch(/<button[^>]*>.*A story/s);
    // Two controls, one per act (ADR-0096 am.1 "Answers" Q1): the headline opens the piece, and
    // the quiet "Not this one" beside it states that the piece is not for this reader. The pair
    // is pinned, and so is the fact that the dismiss control names the item it acts on.
    expect(body.match(/<button/g) ?? []).toHaveLength(2);
    expect(body).toMatch(/<button[^>]*data-not-this-one="story"[^>]*>Not this one</);
  });
  it("keeps inactive reader sheets noninteractive", () => {
    const body = render(Sheet, {
      props: { page, edition, width: 794, height: 1123 },
    }).body;
    expect(body).not.toContain("<button");
  });
  it("keeps a plain plan page noninteractive", () => {
    const body = render(Page, {
      props: { page: plan.pages[0], plan, frame: frameOf(plan) },
    }).body;
    expect(body).not.toContain("<button");
  });
});
