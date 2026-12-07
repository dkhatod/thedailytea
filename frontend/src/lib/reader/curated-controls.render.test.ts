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

/**
 * A section head's title states the item a press opens (`open_item_id`) without claiming the
 * item as a print, and a contents row states the page it turns to (`page_ref`). Both are the
 * plan's data; the reader only draws the control.
 */
describe("a title that opens a story, and a row that turns to a page", () => {
  const headPlan: PagePlan = {
    ...plan,
    pages: [
      {
        n: 1,
        role: "body",
        slack_px: 0,
        primitives: [
          {
            type: "text",
            role: "title",
            open_item_id: "story",
            x_px: 0,
            y_px: 0,
            w_px: 200,
            h_px: 30,
            lines: [{ text: "A story", width_px: 80 }],
          },
        ],
      },
      {
        n: 2,
        role: "contents",
        slack_px: 0,
        primitives: [
          {
            type: "text",
            role: "heading",
            page_ref: 4,
            x_px: 0,
            y_px: 0,
            w_px: 200,
            h_px: 30,
            lines: [{ text: "News", width_px: 40 }],
          },
          {
            type: "text",
            role: "label",
            page_ref: 4,
            x_px: 0,
            y_px: 40,
            w_px: 200,
            h_px: 12,
            lines: [{ text: "4", width_px: 6 }],
          },
        ],
      },
    ],
  };

  it("makes a head's title open the story it prints", () => {
    const body = render(Page, {
      props: {
        page: headPlan.pages[0],
        plan: headPlan,
        frame: frameOf(headPlan),
        interactive: true,
        interactiveItems: ["story"],
      },
    }).body;
    expect(body).toMatch(/data-article-control="story"/);
    expect(body).toContain("Not this one");
  });

  it("makes a contents row turn to its page, and offers no dismissal", () => {
    const body = render(Page, {
      props: {
        page: headPlan.pages[1],
        plan: headPlan,
        frame: frameOf(headPlan),
        interactive: true,
        interactiveItems: ["story"],
      },
    }).body;
    // The row's name and its page number are one destination, and neither offers a dismissal.
    expect((body.match(/data-page-ref="4"/g) ?? []).length).toBe(2);
    expect(body).not.toContain("Not this one");
  });
});
