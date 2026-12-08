#!/usr/bin/env node
// proof.mjs — the art director's eye for proof sheets.
//   node proof.mjs <file.html> [sheet-selector]
// Renders the file, waits for the load beat, and writes a full-page capture plus
// one crop per sheet to /tmp/<name>-proof-*.png at 2x.
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import { pathToFileURL } from "node:url";

const [, , file, sel = ".frame"] = process.argv;
if (!file) {
  console.error("usage: node proof.mjs <file.html> [sheet-selector]");
  process.exit(2);
}
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 2400, height: 1300 }, deviceScaleFactor: 2 });
await p.goto(pathToFileURL(file).href, { waitUntil: "networkidle" });
await p.waitForTimeout(1400); // the load beat must finish before the judge looks
const name = file.split("/").pop().replace(/\.html$/, "");
await p.screenshot({ path: `/tmp/${name}-proof-full.png`, fullPage: true });
const sheets = await p.$$(sel);
for (let i = 0; i < sheets.length; i++) {
  await sheets[i].screenshot({ path: `/tmp/${name}-proof-${i + 1}.png` });
}
await b.close();
console.log(`proof: ${name} — ${sheets.length} sheet(s) → /tmp/${name}-proof-*.png`);
