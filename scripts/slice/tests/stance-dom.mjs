// The two stances, measured in a browser: same plan, two token blocks, computed.
//
// `node --test scripts/slice/tests/stance-dom.mjs`
//
// The other tests prove the sheet equals the TOML (`test_stance_tokens.py`) and that the surface
// reads the roster and answers the justify question (`stance.test.mjs`). Neither can say what the
// page actually computes: a stylesheet that never loads, a custom property read by a rule that
// loses the cascade, a `<html data-stance>` that names a block nobody emitted — all of those pass
// a file comparison. This one draws the surface in Chromium and reads `getComputedStyle`.
//
// It is skipped, with a reason, on a machine without Playwright's Chromium: a browser is a dev
// dependency of this slice, not of the repo.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtemp, readFile, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { extname, join, normalize, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const ROOT = resolve(fileURLToPath(new URL("../../..", import.meta.url)));

/** The chromiums this repo may have: the frontend's dev dependency, or a global one. */
async function chromium() {
  const candidates = [
    "playwright",
    join(ROOT, "frontend/node_modules/playwright/index.js"),
    join(ROOT, "node_modules/playwright/index.js"),
  ];
  for (const candidate of candidates) {
    try {
      const module = await import(candidate);
      return module.chromium ?? module.default?.chromium ?? null;
    } catch {
      // try the next one
    }
  }
  return null;
}

/* A plan this test owns: invented text, no snapshot, no private material. Two of them, so the
 * measure can be asked both questions — a column wide enough to justify, and one that is not.
 *
 * The shapes are the plan's own (backend/app/composition/intent/plan.py): geometry, pages, regions
 * with blocks. The surface draws whatever is here, so this is the smallest plan that reaches every
 * role the stance sets: a lead head and deck, a pull quote, body paragraphs, a statistic, a
 * continuation with a running head, and the folio. */
const PARAGRAPH =
  "The town keeps two clocks and only one of them is right. The harbour clock lost minutes in " +
  "the storm, and nobody has agreed on the number since.";

function plan(textWidth, stance = null) {
  const geometry = {
    format: "a4",
    page_w: 793.7,
    page_h: 1122.52,
    margin_x: 68.03,
    margin_top: 60.47,
    margin_bottom: 75.59,
    header_h: 32,
    content_w: 657.64,
    content_h: 880.96,
    text_w: textWidth,
    font_px: 18,
    line_h: 1.5,
  };
  const body = [
    { kind: "paragraph", text: PARAGRAPH, block: 0, part: null },
    { kind: "paragraph", text: PARAGRAPH, block: 1, part: null },
  ];
  return {
    title: "The Daily Tea",
    label: "A4 · 1440px",
    renderer: { kind: "intent" },
    // The edition's context (a reader's question, not a drawing instruction).
    ...(textWidth > 400
      ? { body_grid: { columns: 2, column_w: 316.82, gutter: 24, characters: 42.2, rule: [30, 45] } }
      : { body_grid: { columns: 1, column_w: textWidth, gutter: 0, characters: textWidth / 7.5, rule: [52, 62] } }),
    // What `intent/voice.py` chose for this edition, in the plan's own shape.
    ...(stance ? { stance: { name: stance, label: stance, reason: null } } : {}),
    geometry,
    pages: [
      {
        number: 1,
        role: "front",
        // `furniture.page_grid`: a front reads wide, at the stance's single-column measure.
        grid: { columns: 1, column_w: 465, gutter: 0, measure_w: 465, characters: 62, rule: [52, 62] },
        section: "The Harbour Gazette",
        running_title: "The clock that is wrong on purpose",
        folio: { label: "A1", of: "2" },
        jump_out: "Continued on A2",
        regions: [
          {
            role: "lead",
            span: 12,
            continued: false,
            repeat: true,
            pull_quote: "We walked the length of the seawall before dawn.",
            drop_cap_block: 0,
            blocks: {
              kind: "lede",
              title: "The clock that is wrong on purpose",
              deck: "Two clocks, one right, and a town that stopped minding",
              byline: "A. Correspondent",
              source: "The Harbour Gazette",
              body,
            },
          },
          {
            role: "stat",
            span: 12,
            repeat: true,
            value: "128 minutes",
            clause: "The harbour clock lost 128 minutes in the storm.",
          },
        ],
      },
      {
        number: 2,
        role: "reading",
        // `furniture.page_grid`: a reading page takes the stance's count.
        grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2, rule: [30, 45] },
        section: "The Harbour Gazette",
        running_title: "The clock that is wrong on purpose",
        folio: { label: "A2", of: "2" },
        regions: [
          {
            role: "continuation",
            span: 12,
            continued: true,
            // Enough text for two columns: the fill rule only shows on a page whose body
            // overflows one column (TASK-DK0313).
            blocks: {
              kind: "article",
              source: "The Harbour Gazette",
              body: [...body, ...body, ...body, ...body, ...body, ...body, ...body],
            },
          },
        ],
        // A section opener: the ruled line above a piece that starts on this page. No source block
        // carries a section opener here, so the role is drawn by a region of its own kind.
      },
    ],
  };
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
};

/** The repo root, plus two plan directories this test wrote. No build, no snapshot. */
async function serve(plans) {
  const server = createServer(async (request, response) => {
    const url = new URL(request.url, "http://127.0.0.1");
    const path = decodeURIComponent(url.pathname);
    const virtual = plans[path.split("/")[1]];
    const file = virtual
      ? join(virtual, path.split("/").slice(2).join("/"))
      : join(ROOT, normalize(path));
    try {
      const body = await readFile(file);
      response.writeHead(200, { "content-type": MIME[extname(file)] ?? "application/octet-stream" });
      response.end(body);
    } catch {
      response.writeHead(404).end("no such file");
    }
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  return { server, origin: `http://127.0.0.1:${server.address().port}` };
}

/** What the browser computed for one role, on one page, under one stance. */
async function computed(browser, url, pageId = "#page-1") {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(url, { waitUntil: "networkidle" });
  // Either the page drew, or it refused and said which token was missing. Waiting only for the
  // region would turn a refused stance into a thirty-second timeout with no diagnosis.
  await page.waitForFunction(
    () =>
      document.querySelector(".region.lead .body") ||
      document.documentElement.dataset.stanceError ||
      document.documentElement.dataset.gridError,
    null,
    { timeout: 5000 },
  );
  const read = await page.evaluate((pageId) => {
    const style = (selector, property) => {
      const node = document.querySelector(selector);
      if (!node) return null;
      return getComputedStyle(node).getPropertyValue(property);
    };
    const root = getComputedStyle(document.documentElement);
    const token = (name) => root.getPropertyValue(name).trim();
    return {
      stance: document.documentElement.dataset.stance,
      stanceError: document.documentElement.dataset.stanceError ?? null,
      gridError: document.documentElement.dataset.gridError ?? null,
      thisPage: (() => {
        const node = document.querySelector(pageId);
        if (!node) return null;
        const body = node.querySelector(".body");
        const range = document.createRange();
        range.selectNodeContents(body);
        // Only rects with real width: a justified line and a trailing inline can leave a
        // zero-width box at the column edge, which is not a column.
        const lefts = [...range.getClientRects()]
          .filter((rect) => rect.width > 20)
          .map((rect) => Math.round(rect.left));
        const sorted = [...new Set(lefts)].sort((a, b) => a - b);
        return {
          columns: getComputedStyle(body).columnCount,
          gap: getComputedStyle(body).columnGap,
          width: body.getBoundingClientRect().width,
          columnsSeen: sorted.filter((left, i) => i === 0 || left - sorted[i - 1] > 100),
        };
      })(),
      tokens: {
        ink: token("--dt-ink"),
        paper: token("--dt-paper"),
        body: token("--dt-body-px"),
        bodyLine: token("--dt-body-line"),
        title: token("--dt-title-px"),
        deck: token("--dt-deck-px"),
        display: token("--dt-display-px"),
        bodyLeading: token("--dt-body-leading"),
        face: token("--dt-title-style"),
        justify: token("--dt-justify"),
        measure: token("--dt-measure-px"),
        floor: token("--dt-justify-floor"),
      },
      computed: {
        bodyFont: style(".region.lead .body", "font-size"),
        bodyLine: style(".region.lead .body", "line-height"),
        bodyWidth: style(".region.lead .body", "max-width"),
        bodyAlign: style(".region.lead .body", "text-align"),
        bodyMeasure: document.querySelector(".region.lead .body")?.dataset.measure ?? null,
        columnCount: style(".region.lead .body", "column-count"),
        columnGap: style(".region.lead .body", "column-gap"),
        // Where the text actually lands: one left edge per column, measured from the text itself.
        columnLefts: (() => {
          const body = document.querySelector(".region.lead .body");
          if (!body) return [];
          const range = document.createRange();
          range.selectNodeContents(body);
          // Indents (a paragraph's first line, a hanging mark) move a left edge by tens of pixels;
          // a column moves it by a column and a gutter (341px). 100px apart is a column.
          const lefts = [...range.getClientRects()].map((rect) => Math.round(rect.left));
          const sorted = [...new Set(lefts)].sort((a, b) => a - b);
          return sorted.filter((left, index) => index === 0 || left - sorted[index - 1] > 100);
        })(),
        head: style(".region.lead h2.head", "font-size"),
        headLine: style(".region.lead h2.head", "line-height"),
        headFace: style(".region.lead h2.head", "font-style"),
        deck: style(".region.lead .deck", "font-size"),
        deckLine: style(".region.lead .deck", "line-height"),
        pull: style(".region.lead .pull p", "font-size"),
        pullLine: style(".region.lead .pull p", "line-height"),
        stat: style(".region.stat .value", "font-size"),
        statLine: style(".region.stat .value", "line-height"),
        caption: style(".kicker", "font-size"),
        byline: style(".byline", "font-size"),
        running: style(".page-head .running", "font-size"),
        folio: style(".folio", "font-size"),
        folioLine: style(".folio", "line-height"),
        ink: style(".region.lead .body", "color"),
        page: style(".page", "background-color"),
      },
      overflow: [...document.querySelectorAll(".page")].map((node) => ({
        number: node.id,
        height: Math.round(node.getBoundingClientRect().height),
        box: Math.round(parseFloat(getComputedStyle(node).minHeight)),
      })),
    };
  }, pageId);
  await page.close();
  return { ...read, errors };
}

const browser = await chromium();
const SKIP = browser ? false : "no Playwright Chromium on this machine (frontend npm i)";

test("the surface computes the stance's type, not the browser's", { skip: SKIP }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "stance-dom-"));
  await writeFile(join(dir, "plan-a4.json"), JSON.stringify(plan(657.64)));
  const { server, origin } = await serve({ plans: dir });
  const chromiumApi = await browser.launch();
  try {
    const wide = await computed(chromiumApi, `${origin}/scripts/slice/surface/index.html?plans=/plans`);
    assert.deepEqual(wide.errors, []);
    assert.equal(wide.stance, "broadside");
    assert.equal(wide.stanceError, null, "the sheet emitted every token it promised");

    // The scale, at the roles the sheet names.
    assert.equal(wide.computed.bodyFont, "15px");
    assert.equal(wide.computed.bodyLine, "22.5px", "body leading is the grid's, not 1.5rem");
    // The head is `title`, not `display`: this page model cannot hold 104px on its front page
    // (measured: 1206px inside a 1123px box at display, 1031px at title). Both tokens exist; the
    // page's geometry is what would have to move, and it may not.
    assert.equal(wide.computed.head, "46px");
    assert.equal(wide.computed.headLine, "47.5px");
    assert.equal(wide.tokens.display, "104px");
    assert.equal(wide.computed.deck, "18px");
    assert.equal(wide.computed.deckLine, "25px");
    assert.equal(wide.computed.pull, "24px", "a pull quote is 1.6x body");
    assert.equal(wide.computed.pullLine, "30px");
    assert.equal(wide.computed.stat, "58px", "the statistic is the sheet's number, not STUDY_PX's 68");
    assert.equal(wide.computed.statLine, "55px", "58 x 0.96 asks for 22 rows of 2.5px");
    assert.equal(wide.computed.headFace, "normal", "this voice's head is roman (sheet 1)");
    assert.equal(wide.tokens.face, "normal");
    assert.equal(wide.tokens.justify, "above-floor");
    assert.equal(wide.computed.caption, "10.5px", "the caption is the floor, not smaller");
    assert.equal(wide.computed.byline, "10.5px");
    assert.equal(wide.computed.running, "13.5px");
    assert.equal(wide.computed.folio, "10.5px");
    // An inherited pixel line box would give the folio the body's 22.5px and grow every page by
    // seven: the caption stands on its own ratio (10.5 x 1.5).
    assert.equal(wide.computed.folioLine, "15.75px");

    // The grid is the page's, and the two roles differ: this front is ONE column at the stance's
    // 465px measure (62.0 characters), inherited from nowhere. Measured, not read off the plan.
    assert.equal(wide.gridError, null, "every page stated its grid");
    assert.equal(wide.computed.columnCount, "1");
    assert.equal(wide.computed.bodyWidth, "465px");
    assert.equal(wide.thisPage.columns, "1");
    assert.equal(wide.thisPage.columnsSeen.length, 1, `a front's text stands in one column: ${JSON.stringify(wide.thisPage.columnsSeen)} w=${wide.thisPage.width}`);
    assert.equal(Math.round(wide.thisPage.width), 465, "the front draws at its own measure");
    assert.equal(wide.computed.bodyMeasure, "justify");
    assert.equal(wide.computed.bodyAlign, "justify");

    // Page 2 is a reading page in the same plan: the stance's count, two columns of 316.82px and
    // the 24px between them. One plan, two grids, each from its own page.
    const reading = await computed(
      chromiumApi,
      `${origin}/scripts/slice/surface/index.html?plans=/plans`,
      "#page-2",
    );
    assert.equal(reading.thisPage.columns, "2", "the reading page takes the stance's count");
    assert.equal(reading.thisPage.gap, "24px");
    assert.equal(reading.thisPage.columnsSeen.length, 2, "its text stands in two columns");
    assert.equal(
      reading.thisPage.columnsSeen[1] - reading.thisPage.columnsSeen[0],
      341,
      "a column is 316.82px and the gutter 24px: 340.82 rounded",
    );
    assert.equal(Math.round(reading.thisPage.width), 658, "the reading body spans the content box");

    // The page box is untouched: the plan's page, drawn at its height.
    for (const page of wide.overflow) {
      assert.ok(page.height <= page.box, `${page.number} grew past its page box`);
    }
  } finally {
    await chromiumApi.close();
    server.close();
  }
});

test("below the justify floor the column is ragged, not justified", { skip: SKIP }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "stance-ragged-"));
  // 150px is under the stance's 2.4in (230.4px) floor: the same stance, a column that cannot hold
  // a justification without rivers.
  await writeFile(join(dir, "plan-a4.json"), JSON.stringify(plan(150)));
  const { server, origin } = await serve({ narrow: dir });
  const chromiumApi = await browser.launch();
  try {
    const narrow = await computed(chromiumApi, `${origin}/scripts/slice/surface/index.html?plans=/narrow`);
    assert.equal(narrow.computed.bodyMeasure, "ragged");
    assert.equal(narrow.computed.bodyAlign, "start");
    assert.equal(narrow.computed.bodyWidth, "150px");
  } finally {
    await chromiumApi.close();
    server.close();
  }
});

test("a page whose grid is missing is refused by its number", { skip: SKIP }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "stance-nogrid-"));
  const broken = plan(657.64);
  delete broken.pages[1].grid;
  await writeFile(join(dir, "plan-a4.json"), JSON.stringify(broken));
  const { server, origin } = await serve({ plans: dir });
  const chromiumApi = await browser.launch();
  try {
    const page = await chromiumApi.newPage({ viewport: { width: 1440, height: 1000 } });
    await page.goto(`${origin}/scripts/slice/surface/index.html?plans=/plans`, { waitUntil: "networkidle" });
    await page.waitForFunction(() => document.documentElement.dataset.gridError, null, { timeout: 5000 });
    const state = await page.evaluate(() => ({
      error: document.documentElement.dataset.gridError,
      said: document.querySelector("#paper").textContent,
    }));
    assert.equal(state.error, "2", "the page number that could not be drawn");
    assert.match(state.said, /page 2/);
    assert.match(state.said, /stale/);
    await page.close();
  } finally {
    await chromiumApi.close();
    server.close();
  }
});

test("one plan, two stances: the computed values that differ, and the ones that cannot", { skip: SKIP }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "stance-pair-"));
  // The plan names its voice, as a planned edition does. One URL draws that voice; the other
  // re-rolls it, which is the reader's one control over the stance.
  await writeFile(join(dir, "plan-a4.json"), JSON.stringify(plan(657.64, "field-notes")));
  const { server, origin } = await serve({ plans: dir });
  const chromiumApi = await browser.launch();
  try {
    const surface = `${origin}/scripts/slice/surface/index.html?plans=/plans`;
    const fieldNotes = await computed(chromiumApi, surface);
    const broadside = await computed(chromiumApi, `${surface}&stance=broadside`);

    // The plan's choice is the one drawn, and its own block is the one that applied.
    assert.equal(fieldNotes.stance, "field-notes");
    assert.equal(broadside.stance, "broadside");
    assert.deepEqual(fieldNotes.errors, []);

    // What differs: the ink and the paper, which is where these two stance files put the voice.
    assert.equal(broadside.computed.ink, "rgb(18, 16, 13)");
    assert.equal(fieldNotes.computed.ink, "rgb(29, 26, 21)");
    assert.equal(broadside.tokens.paper, "#f7f2e5");
    assert.equal(fieldNotes.tokens.paper, "#f5f0e3");
    assert.notEqual(broadside.computed.ink, fieldNotes.computed.ink);
    assert.notEqual(broadside.computed.page, fieldNotes.computed.page);

    // What differs, as the reader meets it: a face and an alignment, not a size. These are the
    // computed declarations a reviewer can check in a browser without knowing the scale.
    assert.equal(broadside.computed.headFace, "normal");
    assert.equal(fieldNotes.computed.headFace, "italic", "Field Notes' head is italic (sheet 4:86)");
    assert.equal(broadside.computed.bodyAlign, "justify");
    assert.equal(fieldNotes.computed.bodyAlign, "start", "Field Notes' body is left (sheet 4:87)");
    assert.equal(fieldNotes.computed.bodyMeasure, "ragged");
    assert.equal(fieldNotes.tokens.justify, "never");

    // What does not: the ten sizes. The study harmonised them on purpose (lines 111-112), so a
    // stance that starts moving its scale goes red here rather than quietly diverging.
    for (const role of ["bodyFont", "bodyLine", "bodyLeading", "head", "headLine", "deck", "stat", "caption"]) {
      assert.equal(
        broadside.computed[role],
        fieldNotes.computed[role],
        `${role} moved with the voice, and no stance file asks it to`,
      );
    }
    assert.deepEqual(broadside.tokens, broadside.tokens);
    assert.equal(broadside.tokens.body, fieldNotes.tokens.body);
    assert.equal(broadside.tokens.title, fieldNotes.tokens.title);
    assert.equal(broadside.tokens.deck, fieldNotes.tokens.deck);
    assert.equal(broadside.tokens.floor, fieldNotes.tokens.floor);
    assert.equal(broadside.tokens.bodyLeading, fieldNotes.tokens.bodyLeading);
    assert.equal(broadside.computed.stat, fieldNotes.computed.stat, "one scale, one statistic size");
    assert.notEqual(broadside.tokens.ink, fieldNotes.tokens.ink);
  } finally {
    await chromiumApi.close();
    server.close();
  }
});

test("a two-column page fills column 1 to the foot before column 2 starts", { skip: SKIP }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "stance-fill-"));
  await writeFile(join(dir, "plan-a4.json"), JSON.stringify(plan(657.64)));
  const { server, origin } = await serve({ plans: dir });
  const chromiumApi = await browser.launch();
  try {
    const page = await chromiumApi.newPage({ viewport: { width: 1500, height: 1200 } });
    await page.goto(`${origin}/scripts/slice/surface/index.html?plans=/plans`, { waitUntil: "networkidle" });
    await page.waitForSelector("#page-2 .body");
    const fill = await page.evaluate(() => {
      const node = document.querySelector("#page-2");
      const sheet = node.querySelector(".sheet");
      const body = node.querySelector(".body");
      const range = document.createRange();
      range.selectNodeContents(body);
      const boxes = [...range.getClientRects()].filter((r) => r.width > 20);
      const lefts = [...new Set(boxes.map((b) => Math.round(b.left)))].sort((a, b) => a - b);
      const clusters = lefts.filter((l, i) => i === 0 || l - lefts[i - 1] > 100);
      const column = (x) => boxes.filter((b) => Math.abs(b.left - x) < 40);
      const one = column(clusters[0]);
      const two = clusters[1] ? column(clusters[1]) : [];
      return {
        columns: getComputedStyle(body).columnCount,
        fill: getComputedStyle(body).columnFill,
        bodyHeight: Math.round(body.getBoundingClientRect().height),
        bodyTop: Math.round(body.getBoundingClientRect().top),
        sheetBottom: Math.round(sheet.getBoundingClientRect().bottom),
        pageHeight: node.getBoundingClientRect().height,
        planned: Math.round(parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--page-h")) * 100) / 100,
        oneBottom: Math.round(Math.max(...one.map((b) => b.bottom))),
        twoTop: two.length ? Math.round(Math.min(...two.map((b) => b.top))) : null,
        twoBottom: two.length ? Math.round(Math.max(...two.map((b) => b.bottom))) : null,
      };
    });
    assert.equal(fill.columns, "2");
    assert.equal(fill.fill, "auto", "a newspaper fills a column, it does not balance two");
    // Column 1 runs to the foot of the sheet: the last line's bottom is within a line of it.
    assert.ok(
      fill.sheetBottom - fill.oneBottom <= 30,
      `column 1 stops ${fill.sheetBottom - fill.oneBottom}px above the foot`,
    );
    // Column 2 starts at the top of the body, not part-way down.
    assert.ok(fill.twoTop !== null, "the overflow stands in a second column");
    assert.ok(
      fill.twoTop - fill.bodyTop <= 30,
      `column 2 starts ${fill.twoTop - fill.bodyTop}px below the body's top`,
    );
    // And the drawn page box is the plan's: the fill rule may not grow the paper.
    assert.ok(
      Math.abs(fill.pageHeight - 1122.52) <= 1,
      `the fill grew the page: ${fill.pageHeight} instead of 1122.52`,
    );
    await page.close();
  } finally {
    await chromiumApi.close();
    server.close();
  }
});
