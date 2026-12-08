import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import { PLACED } from "../server/fixtures";
import type { EditionPageData } from "../layout/types";
import type { PagePlan } from "../curated/page-plan";
import PrintEdition from "./PrintEdition.svelte";

const palette = {
  stock: "#fff",
  accent: "#000",
  paper: "#fff",
  ink: "#000",
  chalk: "#fff",
  soft: "#777",
};
const plan = (frame_id: string): PagePlan => ({
  schema_version: "1",
  edition_id: "test",
  frame_id,
  palette,
  pages: [{ n: 1, role: "body", slack_px: 0, primitives: [] }],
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
