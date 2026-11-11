// The drawer prints the verdict the plan made, not a copy of it.
//
// `node --test scripts/slice/tests/drawer.test.mjs`
//
// Two maps could carry a device verdict, and only one is authoritative. The plan's **edition
// level** (`structure`, `devices`) records `used` beside the reason; the **page** copy carried
// the reason alone, and the drawer read the page copy. A device that printed therefore read as
// "withheld" on every page (harness-local/answers.md Q82 2).
//
// The first test draws a page that still carries that copy, so a drawer that reads it again
// goes red for the class, not only for the instance. The second draws the page the plan emits
// now — regions and no device copy — and checks the sheet still prints: every source block, the
// stat region, the folio, and both verdicts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const SURFACE = new URL("../surface/slice.js", import.meta.url);

/* A DOM, small enough to read.
 *
 * The surface draws with `document.createElement`, `append`, attributes and `textContent`, and
 * nothing it draws needs layout, so this stands in for a browser without one: no jsdom, no
 * Playwright, no server. Layout-dependent drawing (`pageCues`, `placeContinued`) is not
 * exercised here, and this test does not claim it is. */
class Text {
  constructor(text) {
    this.text = String(text);
    this.childNodes = [];
    this.attributes = {};
  }
  get textContent() {
    return this.text;
  }
  set textContent(value) {
    this.text = String(value);
  }
}

class Node {
  constructor(tag = "") {
    this.tag = tag;
    this.childNodes = [];
    this.attributes = {};
    this.dataset = {};
    this.style = { setProperty() {} };
    this.classList = {
      add: (name) => {
        this.attributes.class = `${this.className} ${name}`.trim();
      },
    };
  }
  append(...kids) {
    for (const kid of kids.flat()) {
      if (kid !== null && kid !== undefined) this.childNodes.push(kid);
    }
  }
  replaceChildren(...kids) {
    this.childNodes = [];
    this.append(...kids);
  }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }
  getAttribute(name) {
    return this.attributes[name] ?? null;
  }
  hasAttribute(name) {
    return name in this.attributes;
  }
  addEventListener() {}
  querySelectorAll() {
    return [];
  }
  get className() {
    return this.attributes.class ?? "";
  }
  set className(value) {
    this.attributes.class = value;
  }
  get textContent() {
    return this.childNodes.map((kid) => kid.textContent).join("");
  }
  set textContent(value) {
    this.childNodes = [new Text(value)];
  }
}

/** Every node the drawing made, in document order. */
function walk(node, out = []) {
  out.push(node);
  for (const kid of node.childNodes ?? []) walk(kid, out);
  return out;
}

const byClass = (root, name) =>
  walk(root).filter((node) => (node.className ?? "").split(" ").includes(name));

const withAttribute = (root, name) =>
  walk(root).filter((node) => name in (node.attributes ?? {}));

/** What the drawer says on one page, as the reader could read it. */
const verdicts = (page) => byClass(page, "why")[0].textContent;

/** The sheet, without the head and the drawer: what the page actually prints. */
const sheet = (page) => byClass(page, "sheet")[0];

// The surface is a classic script that boots itself, so the test gives it the globals it asks
// for and takes the two functions it draws with. `fetch` refuses: this test hands it a plan.
globalThis.Node = Node;
globalThis.document = {
  createElement: (tag) => new Node(tag),
  createTextNode: (text) => new Text(text),
  querySelector: () => new Node("div"),
  querySelectorAll: () => [],
  documentElement: { style: { setProperty() {} }, dataset: {} },
  body: { dataset: {}, classList: { toggle() {} } },
};
globalThis.addEventListener = () => {};
globalThis.innerWidth = 1440;
globalThis.location = { search: "" };
globalThis.fetch = () => Promise.reject(new Error("this test hands the surface its plan"));

const surface = new Function(
  `${readFileSync(SURFACE, "utf8")}\nreturn { pageView };`,
)();

/* The plan's edition level: the one record that says whether a device printed. */
const EDITION = {
  title: "The Daily Tea",
  label: "A4 · 1440px",
  devices: {
    figure: {
      used: true,
      repeats: true,
      reason: {
        kind: "device",
        code: "figure.number-with-context",
        params: { block: 0, value: "128 minutes" },
      },
      payload: null,
      height_px: 61.0,
    },
    pull_quote: {
      used: false,
      repeats: true,
      reason: { kind: "device", code: "quote.no-verbatim-sentence", params: {} },
      payload: null,
      height_px: 0.0,
    },
  },
  structure: {
    continuation: {
      used: true,
      repeats: false,
      reason: {
        kind: "structure",
        code: "continuation.capacity-break",
        params: { blocks: 22, pages: 3 },
      },
      payload: null,
      height_px: 0.0,
    },
  },
};

/* What a page carried until this change: each reason, and no `used` to read.
 *
 * Keeping it in the fixture is the point. If a future drawer reads the page copy again, these
 * verdicts come out of it as "withheld" and the first test goes red. */
const PAGE_COPY = {
  devices: {
    figure: {
      kind: "device",
      code: "figure.number-with-context",
      params: { block: 0, value: "128 minutes" },
    },
    pull_quote: { kind: "device", code: "quote.no-verbatim-sentence", params: {} },
  },
  structure: {
    continuation: {
      kind: "structure",
      code: "continuation.capacity-break",
      params: { blocks: 22, pages: 3 },
    },
  },
};

// A page states its grid (`furniture.page_grid`); the renderer refuses a page without one.
const GRID = { columns: 1, column_w: 465, gutter: 0, measure_w: 465, characters: 62 };

const LEAD = {
  grid: GRID,
  role: "lead",
  span: 12,
  continued: false,
  ranges: [{ start: 0, end: 2 }],
  blocks: {
    kind: "article",
    source: "The Example",
    title: "The clock that keeps its own record",
    body: [
      { block: 0, kind: "paragraph", text: "The keeper of the clock keeps his own record." },
      { block: 1, kind: "paragraph", text: "He writes in pencil, in a drawer nobody opens." },
    ],
  },
};

const STAT = {
  role: "stat",
  span: 4,
  value: "128 minutes",
  clause: "the harbour clock runs slow",
};

const FRONT = {
  grid: GRID,
  number: 1,
  role: "front",
  folio: { label: "A4", of: "2" },
  reason: { kind: "page", code: "page.opens-the-edition", params: {} },
  ...PAGE_COPY,
  regions: [LEAD],
  jump_out: "Continued on A4 2",
  jump_out_block: 1,
};

const READING = {
  grid: GRID,
  number: 2,
  role: "reading",
  folio: { label: "A4", of: "2" },
  reason: { kind: "page", code: "page.carries-the-rest", params: {} },
  ...PAGE_COPY,
  regions: [LEAD, STAT],
  jump_in: "continued from A4 1",
};

test("the drawer prints the edition's verdict, even where a page still carries a copy", () => {
  const front = verdicts(surface.pageView(FRONT, 2, EDITION));
  const reading = verdicts(surface.pageView(READING, 2, EDITION));

  // The device the edition used, on the first page, reads as used.
  assert.match(front, /figure: used/);
  assert.doesNotMatch(front, /figure: withheld/);
  // The device it withheld, on the second page, reads as withheld.
  assert.match(reading, /pull_quote: withheld/);
  assert.doesNotMatch(reading, /pull_quote: used/);
  // `structure` is read from the same level as `devices`.
  assert.match(reading, /continuation: used/);
  // The code beside the verdict is the plan's, printed once.
  assert.match(front, /device:figure\.number-with-context/);
  // The page's own reason still says why *this* page, and still comes from the page.
  assert.match(front, /page:page\.opens-the-edition/);
  assert.match(reading, /page:page\.carries-the-rest/);
});

test("a page with no device copy still draws its sheet and both verdicts", () => {
  // The page as `surface_plan` emits it now: what it is, where its cues go, and its regions.
  const page = {
    grid: GRID,
    number: 2,
    role: "reading",
    folio: { label: "A4", of: "3" },
    reason: { kind: "page", code: "page.carries-the-rest", params: {} },
    regions: [LEAD, STAT],
    jump_in: "continued from A4 1",
    jump_out: "Continued on A4 3",
    jump_out_block: 4,
  };
  assert.equal("devices" in page, false, "the plan no longer states a device verdict per page");
  assert.equal("structure" in page, false);

  const drawn = surface.pageView(page, 3, EDITION);

  // Every source block the page carries prints, once, in reading order.
  const blocks = withAttribute(sheet(drawn), "data-block");
  assert.deepEqual(
    blocks.map((node) => node.attributes["data-block"]),
    ["0", "1"],
    "the story region's body draws in order",
  );
  assert.deepEqual(
    blocks.map((node) => node.textContent),
    page.regions[0].blocks.body.map((row) => row.text),
    "a drawn paragraph is the source's own text",
  );
  // The stat region draws from its own region row, not from a device verdict.
  assert.equal(byClass(sheet(drawn), "stat").length, 1);
  assert.match(byClass(drawn, "value")[0].textContent, /128 minutes/);
  // The folio prints the plan's label and the cue it states.
  assert.match(byClass(drawn, "folio")[0].textContent, /A4 \/ 3/);
  assert.match(byClass(drawn, "folio")[0].textContent, /Continued on A4 3/);
  // And the drawer still prints both verdicts, from the edition level.
  assert.match(verdicts(drawn), /figure: used/);
  assert.match(verdicts(drawn), /pull_quote: withheld/);
});
