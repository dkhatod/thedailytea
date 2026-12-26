import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import { PLACED } from "../server/fixtures";
import type { EditionPageData } from "../layout/types";
import type { ReaderPagePlan } from "../curated/page-plan";
import PrintEdition from "./PrintEdition.svelte";

const palette = {
  stock: "#fff",
  accent: "#000",
  paper: "#fff",
  ink: "#000",
  chalk: "#fff",
  soft: "#777",
};
const plan = (frame_id: string): ReaderPagePlan => ({
  schema_version: "1",
  edition_id: "test",
  frame_id,
  palette,
  pages: [{ n: 1, role: "body", primitives: [] }],
});
const data = {
  slug: "placed",
  edition: { ...PLACED, pagePlan: plan("phone") },
  previous: null,
  next: null,
  editions: [],
  hasMore: false,
} as EditionPageData;

describe("print edition", () => {
  it("prints the A4 plan instead of the phone screen plan", () => {
    const html = render(PrintEdition, {
      props: { data, printPlan: plan("a4") },
    }).body;
    expect(html).toContain("794px");
    expect(html).not.toContain("390px");
  });
  it("does not print phone sheets when A4 is unavailable", () => {
    const html = render(PrintEdition, {
      props: { data, printPlan: null },
    }).body;
    expect(html).toContain("A4 print edition is unavailable");
    expect(html).not.toContain("390px");
  });
});

it("does not fall back to legacy sheets while a curated plan is still loading", () => {
  const waiting = {
    ...data,
    edition: { ...data.edition, pagePlan: null, planUrl: "/plan/a4" },
  };
  const html = render(PrintEdition, {
    props: { data: waiting, printPlan: null },
  }).body;
  expect(html).toContain("A4 print edition is unavailable");
});

it("refuses a phone plan passed as print output", () => {
  const html = render(PrintEdition, {
    props: { data, printPlan: plan("phone") },
  }).body;
  expect(html).toContain("A4 print edition is unavailable");
  expect(html).not.toContain("390px");
});

it("prints the edition source credits once in the print footer", () => {
  const credited = {
    ...data,
    edition: {
      ...data.edition,
      credits: [
        { text: "Data from Example", url: "https://example.org/data" },
        { text: "Data from Example", url: "https://example.org/data" },
      ],
    },
  } as EditionPageData;
  const html = render(PrintEdition, {
    props: { data: credited, printPlan: plan("a4") },
  }).body;
  expect(html.match(/Data from Example/g)).toHaveLength(1);
  expect(html).toContain("curated-print-credit");
  expect(html).toContain('href="https://example.org/data"');
  expect(html).toContain('rel="noopener noreferrer"');
  expect(html.match(/curated-print-sheet/g)).toHaveLength(1);
});

it("renders one sheet per plan page in the print palette", () => {
  const screen = { ...palette, stock: "#f5efe3", paper: "#f5efe3", ink: "#111" };
  const printed = { ...palette, stock: "#fff", paper: "#fff", ink: "#000" };
  const multi: ReaderPagePlan = {
    ...plan("a4"),
    palette: screen,
    print_palette: printed,
    pages: [
      { n: 1, role: "body", primitives: [] },
      { n: 2, role: "body", primitives: [] },
      { n: 3, role: "body", primitives: [] },
    ],
  };
  const html = render(PrintEdition, {
    props: { data, printPlan: multi },
  }).body;
  expect([...html.matchAll(/class="[^"]*\bcurated-print-sheet\b/g)]).toHaveLength(3);
  expect(html).toContain('aria-label="Page 1"');
  expect(html).toContain("#fff");
  expect(html).not.toContain("#f5efe3");
});
