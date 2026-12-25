import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { render } from "svelte/server";
import type { ReaderPagePlan } from "./page-plan";
import HomePrint from "./HomePrint.svelte";

const palette = {
  stock: "#f5efe3",
  accent: "#7a2a18",
  paper: "#f5efe3",
  ink: "#1f1a14",
  chalk: "#f5efe3",
  soft: "#6f6656",
};
const printed = {
  ...palette,
  stock: "#fff",
  paper: "#fff",
  ink: "#000",
  chalk: "#fff",
};

function plan(pages: number): ReaderPagePlan {
  return {
    schema_version: "14",
    edition_id: "test",
    frame_id: "a4",
    palette,
    print_palette: printed,
    pages: Array.from({ length: pages }, (_, index) => ({
      n: index + 1,
      role: "body",
      primitives: [],
    })),
  };
}

describe("home print sheet", () => {
  it("renders one A4 landscape sheet with eight fold panels and printed marks", () => {
    const html = render(HomePrint, { props: { plan: plan(8) } }).body;
    expect([...html.matchAll(/class="[^"]*\bhome-print-sheet\b/g)]).toHaveLength(1);
    expect([...html.matchAll(/class="[^"]*\bhome-print-panel\b/g)]).toHaveLength(8);
    expect(html).toMatch(/width:\s*1123px/);
    expect(html).toMatch(/height:\s*794px/);
    expect([...html.matchAll(/data-fold="column"/g)]).toHaveLength(3);
    expect([...html.matchAll(/data-fold="row"/g)]).toHaveLength(1);
    expect([...html.matchAll(/data-cut="centre"/g)]).toHaveLength(1);
    const labels = [...html.matchAll(/data-booklet-page="(\d+)"/g)].map((match) => match[1]);
    expect(labels).toEqual(["5", "4", "3", "2", "6", "7", "8", "1"]);
    const rotations = [...html.matchAll(/data-rotation="(\d+)"/g)].map((match) => match[1]);
    expect(rotations).toEqual(["180", "180", "180", "180", "0", "0", "0", "0"]);
    for (let page = 1; page <= 8; page += 1) expect(html).toContain(`>P${page}<`);
    expect([...html.matchAll(/class="[^"]*\bcurated-page\b/g)]).toHaveLength(8);
  });

  it("uses the print palette instead of the screen stock", () => {
    const html = render(HomePrint, { props: { plan: plan(8) } }).body;
    expect(html).toContain("#fff");
    expect(html).not.toContain("#f5efe3");
  });

  it("pads a short edition with blank panels and renders only the supplied pages", () => {
    const html = render(HomePrint, { props: { plan: plan(3) } }).body;
    expect([...html.matchAll(/class="[^"]*\bcurated-page\b/g)]).toHaveLength(3);
    expect([...html.matchAll(/data-blank="true"/g)]).toHaveLength(5);
    expect([...html.matchAll(/data-blank="false"/g)]).toHaveLength(3);
    expect(html).toContain('aria-label="Blank panel"');
    for (let page = 1; page <= 8; page += 1) expect(html).toContain(`>P${page}<`);
  });

  it("loads every drawn picture eagerly for the single sheet", () => {
    const lead = JSON.parse(
      readFileSync(new URL("./fixtures/lead.json", import.meta.url), "utf8"),
    ) as ReaderPagePlan;
    const html = render(HomePrint, { props: { plan: lead } }).body;
    expect(html).toContain('loading="eager"');
    expect(html).not.toContain('loading="lazy"');
  });

  it("puts the first eight pages on one sheet when the plan holds more", () => {
    const html = render(HomePrint, { props: { plan: plan(9) } }).body;
    expect([...html.matchAll(/class="[^"]*\bcurated-page\b/g)]).toHaveLength(8);
    expect([...html.matchAll(/data-blank="true"/g)]).toHaveLength(0);
    expect(html).toContain('aria-label="Page 8"');
    expect(html).not.toContain('aria-label="Page 9"');
  });
});
