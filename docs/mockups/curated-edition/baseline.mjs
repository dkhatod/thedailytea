#!/usr/bin/env node
// Record what `edition.html` lays out: a MEASURING TOOL, whose static output
// (`baseline-static.json`) was RETIRED when the token sheet became the source of every
// value. Run it to re-measure against today's sheet, not to compare with the old table.
//
//   node baseline.mjs docs/mockups/curated-edition/edition.html [out.json]
//
// Loads the file in headless Chromium at 1440 x 900, drives every edition through
// `window.__mock.go`, renders every page (print mode), and writes one record per edition:
// the flow's own `FIT_REPORT` rows (page, slack, strips, ladder) and the page membership the
// DOM actually prints (feature ids, item ids, block refs, rundown rows). Both are kept: the
// report is what the flow believes, the membership is what a reader would see, and a step-2
// difference must be explained in either.
//
// It refuses to write a baseline whose faces did not load. A missing face is laid out in the
// fallback serif and gives *plausible* numbers — every size agreeing to 0.00 px is the tell
// (harness-local/agent-workflow/evidence/dk0370/font-cuts.md). This check is why the file is
// worth committing.
//
// Run it against the Google-CDN state and against the static-cut state and diff the two: that
// diff is the measured cost of shipping the cuts (DK0370a).
import { pathToFileURL } from "node:url";
import { readFileSync, writeFileSync } from "node:fs";
import { basename } from "node:path";

import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";

const FILE = process.argv[2];
const OUT = process.argv[3] || null;
if (!FILE) {
  console.error("usage: node baseline.mjs <edition.html> [out.json]");
  process.exit(2);
}

const VIEWPORT = { width: 1440, height: 900 };
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: VIEWPORT });
await page.goto(pathToFileURL(FILE).href, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => (window.__mock && window.__mock.ready) || null);
await page.waitForTimeout(250);

const faces = await page.evaluate(() => {
  const used = new Set();
  for (const element of document.querySelectorAll("body *")) {
    if (!element.textContent.trim()) continue;
    const family = getComputedStyle(element).fontFamily.split(",")[0].replace(/["']/g, "").trim();
    if (family) used.add(family);
  }
  return {
    used: [...used].sort(),
    declared: [...document.fonts].map((face) => ({
      family: face.family.replace(/["']/g, ""),
      weight: face.weight,
      style: face.style,
      status: face.status,
    })),
  };
});
// A declared face nothing draws in stays `unloaded`, which is not a failure. A face the page
// draws in must be `loaded`: an unloaded one is drawn in the fallback serif, and every size
// then agrees to 0.00 px, which reads like a success (scout's report, DK0370).
const unloaded = faces.declared.filter(
  (face) => face.status !== "loaded" && faces.used.includes(face.family),
);
if (unloaded.length) {
  console.error("refusing to write a baseline: these faces did not load");
  for (const face of unloaded) console.error(`  ${face.family} ${face.weight} ${face.style} ${face.status}`);
  await browser.close();
  process.exit(1);
}

const keys = await page.evaluate(() => (window.__mock.editions || []).map((e) => e.key));
if (!keys.length) {
  console.error("no editions: the page must expose window.__mock.editions");
  process.exit(2);
}

const record = { file: basename(FILE), viewport: VIEWPORT, faces, editions: {} };
for (const key of keys) {
  await page.evaluate((k) => window.__mock.go(k, 0), key);
  await page.evaluate(() => window.__mock.printMode(true));
  await page.waitForTimeout(120);
  const pages = await page.evaluate(() => {
    const list = [...document.querySelectorAll("section[data-page]")].map((section) => {
      const ids = (selector, attribute) =>
        [...section.querySelectorAll(selector)]
          .map((el) => el.getAttribute(attribute))
          .filter(Boolean);
      const blocks = ids("[data-block]", "data-block").map((value) => value.split(":")[0]);
      return {
        page: Number(section.getAttribute("data-page")),
        role: section.getAttribute("data-role"),
        lead: section.getAttribute("data-lead"),
        features: (section.getAttribute("data-feature") || "").split(" ").filter(Boolean),
        items: [...new Set([...ids("[data-ref-item]", "data-ref-item"), ...blocks])].sort(),
        rundown: ids("[data-rundown-id]", "data-rundown-id"),
        pairings: ids("[data-pairing-id]", "data-pairing-id"),
        notes: ids("[data-note-for]", "data-note-for"),
      };
    });
    return list.sort((a, b) => a.page - b.page);
  });
  const report = await page.evaluate((k) => window.__mock.report(k), key);
  await page.evaluate(() => window.__mock.printMode(false));
  record.editions[key] = {
    pages: pages.length,
    page_numbers: pages.map((p) => p.page),
    report,
    membership: pages,
  };
  const slack = report.reduce((sum, row) => sum + (row.slack || 0), 0);
  console.log(`${key}: ${pages.length} pages, slack total ${slack} px, holes ${report.filter((r) => r.slack > 0).length}`);
}
await browser.close();

const body = JSON.stringify(record, null, 1) + "\n";
if (OUT) writeFileSync(OUT, body);
else process.stdout.write(body);
console.log(OUT ? `wrote ${OUT} (${readFileSync(OUT).length} bytes)` : "no output path: printed only");
