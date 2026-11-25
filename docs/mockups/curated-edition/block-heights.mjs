#!/usr/bin/env node
/**
 * The per-block height table: what the browser actually draws for each block (DK0373).
 *
 * RETIRED OUTPUT: `block-heights-static.json` was deleted when the token sheet became the
 * source (a table measured on `edition.html`'s own hand-set CSS is a second author). The tool
 * stays: run it to re-measure against today's sheet.
 *
 * `edition.html` lays out the seven fixture editions with `flow.js` on the static cuts.
 * This measures every *block* it draws — a spanning head, a heading, a quote, a notice
 * card, a margin note, a pairing line, a rundown row — in page pixels, and writes the
 * table the server-side block renderer is proved against:
 *
 *   node docs/mockups/curated-edition/block-heights.mjs [out.json]
 *
 * Each record names what it measured (`kind`), which item it belongs to (`item`, from the
 * markup's own ids or from the title its text starts with), the width it was drawn at and
 * its height. A block is a CSS fact, not a guess: this file is why the port can be proved
 * block by block instead of only page by page.
 */
import { pathToFileURL } from 'node:url';
import { basename } from 'node:path';
import { writeFileSync } from 'node:fs';

import { chromium } from '../../../frontend/node_modules/playwright/index.mjs';

const FILE = process.argv[2] || 'docs/mockups/curated-edition/edition.html';
const OUT = process.argv[3] || null;
const VIEWPORT = { width: 1440, height: 900 };

// What the flow draws, and how to name it. The order matters: the first match wins.
const PARTS = [
  { kind: 'head', selector: '[data-strip="head"]' },
  { kind: 'notice-cell', selector: '[data-strip="notices"] [data-cell]' },
  { kind: 'notice-wide', selector: '[data-strip="notices"].cd-wide, .cd-wide' },
  { kind: 'note', selector: '[data-note-for]' },
  { kind: 'pairing', selector: '.pairing-b' },
  { kind: 'rundown-row', selector: '[data-rundown-id]' },
  { kind: 'quote', selector: 'div.q' },
  { kind: 'heading', selector: 'h3.tl-h[data-block]' },
  { kind: 'line', selector: '.tl[data-block]' },
  { kind: 'picture', selector: '.art' },
];

// The end panel is drawn to fill whatever room the last page has left (`.ep{height:...}`),
// so its drawn box is the page's, not the block's. Its own height is what it needs: the
// panel measured with no height at all, at the width `flow.js` measures it before it
// chooses a form (`measure(endHTML(form), W - 48)`).
const END_PANEL_WIDTH = 598;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: VIEWPORT });
await page.goto(pathToFileURL(FILE).href, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => (window.__mock && window.__mock.ready) || null);

const keys = await page.evaluate(() => (window.__mock.editions || []).map((e) => e.key));
const editions = {};
for (const key of keys) {
  await page.evaluate((k) => window.__mock.go(k, 0), key);
  await page.evaluate(() => window.__mock.printMode(true));
  await page.waitForTimeout(120);
  editions[key] = await page.evaluate(
    ({ PARTS, END_PANEL_WIDTH }) => {
      const rows = [];
      const host = document.createElement('div');
      host.className = 'ep';
      host.style.cssText =
        'position:absolute;left:-99999px;top:0;width:646px;height:auto;padding:24px';
      document.body.appendChild(host);
      for (const section of document.querySelectorAll('section[data-page]')) {
        const frame = section.getBoundingClientRect();
        const scale = frame.width / section.offsetWidth;
        const rel = (r) => ({
          x: Math.round((r.left - frame.left) / scale),
          y: Math.round((r.top - frame.top) / scale),
          w: Math.round(r.width / scale),
          h: Math.round(r.height / scale),
        });
        const pageNo = Number(section.getAttribute('data-page'));
        const feature = (section.getAttribute('data-feature') || '').split(' ').filter(Boolean);
        for (const inner of section.querySelectorAll('[data-strip="end"] .ep-in')) {
          const form = ['band', 'stack', 'back'].find((name) =>
            inner.classList.contains('ep-' + name),
          );
          const clone = inner.cloneNode(true);
          clone.style.height = 'auto';
          clone.style.width = END_PANEL_WIDTH + 'px';
          host.replaceChildren(clone);
          const box = clone.getBoundingClientRect();
          rows.push({
            page: pageNo,
            kind: 'end-panel',
            form: form || null,
            item: null,
            block_index: null,
            text: (clone.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 60),
            classes: inner.className,
            feature: null,
            x: 0,
            y: Math.round(box.top - box.top),
            w: END_PANEL_WIDTH,
            h: Math.round(box.height),
          });
        }
        for (const part of PARTS) {
          for (const node of section.querySelectorAll(part.selector)) {
            if (node.closest('[data-cell]') && part.kind === 'picture') continue;
            if (part.kind === 'notice-wide' && node.matches('[data-cell] *')) continue;
            const box = rel(node.getBoundingClientRect());
            if (!box.w || !box.h) continue;
            const marked = node.matches('[data-block]') ? node : node.querySelector('[data-block]');
            const block = (marked && marked.getAttribute('data-block')) || '';
            rows.push({
              page: pageNo,
              kind: part.kind,
              // `a1:7` on a body block; a note's owner; a rundown row's id; else null.
              item:
                node.getAttribute('data-note-for') ||
                node.getAttribute('data-rundown-id') ||
                (block ? block.split(':')[0] : null),
              block_index: block ? Number(block.split(':')[1]) : null,
              // The words it starts with, so a test can name the block it expected.
              text: (node.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 60),
              classes: [...node.classList].join(' '),
              feature: part.kind === 'head' ? feature[0] || null : null,
              ...box,
            });
          }
        }
      }
      host.remove();
      return rows;
    },
    { PARTS, END_PANEL_WIDTH },
  );
  await page.evaluate(() => window.__mock.printMode(false));
}
await browser.close();

const body = JSON.stringify(
  { file: basename(FILE), viewport: VIEWPORT, editions },
  null,
  1,
);
if (OUT) {
  writeFileSync(OUT, body + '\n');
  console.log(`wrote ${OUT}`);
} else {
  process.stdout.write(body + '\n');
}
for (const [key, rows] of Object.entries(editions)) {
  const kinds = rows.reduce((m, r) => ({ ...m, [r.kind]: (m[r.kind] || 0) + 1 }), {});
  console.log(`${key}: ${rows.length} blocks ${JSON.stringify(kinds)}`);
}
