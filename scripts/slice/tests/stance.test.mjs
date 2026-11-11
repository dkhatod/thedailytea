// The surface draws from a stance: two questions a stylesheet cannot answer, tested.
//
// `node --test scripts/slice/tests/stance.test.mjs`
//
// `scripts/slice/surface/stance.css` is generated from a stance file and sets every size, leading
// and colour the page uses (scripts/slice/stance_tokens.py). Two things are left for script, and
// both can be wrong in a way that looks like a design decision:
//
//   1. **A token the sheet promises and does not set** would resolve to the browser's default —
//      a 16px paragraph, a normal leading — and the page would print a type nobody chose. The
//      surface reads the roster the sheet writes (`--dt-token-names`) and refuses to draw.
//   2. **Whether a column is wide enough to justify** is a measurement, not a token: below the
//      stance's floor (`--dt-justify-floor`, 2.4in) the word spaces gape, so the column is set
//      ragged right. Both answers are asserted here, because a rule that is only ever seen in one
//      state is not a rule.
//
// Same fake DOM as `drawer.test.mjs`: enough for what the surface draws, and it does not claim to
// be a browser. The computed-style half needs a real one — `scripts/slice/tests/stance-dom.mjs`.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const SURFACE = new URL("../surface/slice.js", import.meta.url);

class Node {
  constructor(tag = "") {
    this.tag = tag;
    this.childNodes = [];
    this.attributes = {};
    this.dataset = {};
    this.style = { setProperty() {} };
    this.classList = { add() {} };
    this.textContent = "";
  }
  append(...kids) {
    for (const kid of kids.flat()) if (kid != null) this.childNodes.push(kid);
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
  addEventListener() {}
}

/** A surface with the globals it asks for and the four functions this test is about. */
function surfaceWith(globals = {}) {
  const documentElement = new Node("html");
  const bodies = [];
  globalThis.Node = Node;
  globalThis.document = {
    createElement: (tag) => new Node(tag),
    createTextNode: (text) => ({ textContent: text }),
    querySelector: () => new Node("div"),
    querySelectorAll: (sel) => (sel === ".body" ? bodies : []),
    documentElement,
    body: { dataset: {}, classList: { toggle() {} } },
  };
  globalThis.addEventListener = () => {};
  globalThis.innerWidth = 1440;
  globalThis.location = { search: "" };
  globalThis.fetch = () => Promise.reject(new Error("this test hands the surface its plan"));
  globalThis.getComputedStyle = (node) =>
    ({ getPropertyValue: (name) => (node === documentElement ? "" : "") });
  Object.assign(globalThis, globals);
  const api = new Function(
    `${readFileSync(SURFACE, "utf8")}
     return {
       stanceName, stanceRoster, missingTokens, justifies, applyStance, applyMeasure,
       applyPageGrid, pagesWithoutGrid,
     };`,
  )();
  return { api, documentElement, bodies };
}

/** A computed style that answers from a token block, the way a browser would. */
function styleOf(tokens) {
  return (node) => ({
    getPropertyValue: (name) => (node === globalThis.document.documentElement ? tokens[name] ?? "" : ""),
  });
}

const WHOLE = {
  "--dt-token-names":
    "--dt-ink --dt-body-px --dt-body-line --dt-justify --dt-justify-floor --dt-title-style",
  "--dt-ink": "#12100d",
  "--dt-body-px": "15px",
  "--dt-body-line": "22.5px",
  "--dt-justify": "above-floor",
  "--dt-justify-floor": "230.4px",
  "--dt-title-style": "normal",
};

test("the stance is the plan's, and ?stance= re-rolls it", () => {
  const { api } = surfaceWith();
  const chosen = { stance: { name: "field-notes", label: "Field Notes" } };
  // The plan names the voice (`intent/voice.py` chose it): no URL is needed to draw the edition's
  // own paper. A plan from before the choice existed names nothing, and the default still draws.
  assert.equal(api.stanceName(chosen, ""), "field-notes");
  assert.equal(api.stanceName({}, ""), "broadside");
  assert.equal(api.stanceName(null, ""), "broadside");
  // A re-roll overrides the plan, and an empty one does not.
  assert.equal(api.stanceName(chosen, "?stance=broadside"), "broadside");
  assert.equal(api.stanceName(chosen, "?plans=/x&stance=field-notes"), "field-notes");
  assert.equal(api.stanceName(chosen, "?stance="), "field-notes");
});

test("a wholly emitted block names its stance and reports nothing missing", () => {
  const { api, documentElement } = surfaceWith({ getComputedStyle: styleOf(WHOLE) });
  assert.deepEqual(api.missingTokens((name) => WHOLE[name] ?? ""), []);
  api.applyStance("field-notes");
  assert.equal(documentElement.dataset.stance, "field-notes");
  assert.equal(documentElement.dataset.stanceError, undefined);
});

test("a token the sheet promised and did not set is named, not defaulted", () => {
  const holed = { ...WHOLE };
  delete holed["--dt-body-line"];
  const { api, documentElement } = surfaceWith({ getComputedStyle: styleOf(holed) });
  assert.deepEqual(api.missingTokens((name) => holed[name] ?? ""), ["--dt-body-line"]);
  assert.throws(() => api.applyStance("field-notes"), /--dt-body-line/);
  assert.equal(documentElement.dataset.stanceError, "--dt-body-line");
});

test("a sheet with no roster at all is a sheet that cannot be trusted", () => {
  const { api } = surfaceWith({ getComputedStyle: styleOf({}) });
  assert.deepEqual(api.missingTokens(() => ""), ["--dt-token-names"]);
  assert.throws(() => api.applyStance("broadside"), /--dt-token-names/);
});

test("justify is on above the floor and off below it", () => {
  const { api } = surfaceWith();
  assert.equal(api.justifies(465, 230.4), true);
  assert.equal(api.justifies(230.4, 230.4), true);
  assert.equal(api.justifies(230, 230.4), false);
  assert.equal(api.justifies(0, 230.4), false);
  // A column the browser has not laid out (or a sheet that lost the floor) is not justified.
  assert.equal(api.justifies(Number.NaN, 230.4), false);
  assert.equal(api.justifies(465, Number.NaN), false);
  // And a voice that refuses justification is ragged however wide the column grows: the floor is
  // physical, the refusal is a voice (Field Notes' sheet sets its body left).
  assert.equal(api.justifies(465, 230.4, false), false);
  assert.equal(api.justifies(1200, 230.4, false), false);
});

test("each column gets the verdict its own width earns", () => {
  const { api, bodies } = surfaceWith({ getComputedStyle: styleOf(WHOLE) });
  const column = (width) => ({
    dataset: {},
    getBoundingClientRect: () => ({ width }),
  });
  const wide = column(465);
  const narrow = column(180);
  bodies.push(wide, narrow);
  api.applyMeasure((name) => WHOLE[name] ?? "");
  assert.equal(wide.dataset.measure, "justify");
  assert.equal(narrow.dataset.measure, "ragged");
});

test("a stance that refuses justification is ragged at every width", () => {
  const refusing = { ...WHOLE, "--dt-justify": "never" };
  const { api, bodies } = surfaceWith({ getComputedStyle: styleOf(refusing) });
  const column = (width) => ({ dataset: {}, getBoundingClientRect: () => ({ width }) });
  const wide = column(1200);
  const narrow = column(180);
  bodies.push(wide, narrow);
  api.applyMeasure((name) => refusing[name] ?? "");
  assert.equal(wide.dataset.measure, "ragged");
  assert.equal(narrow.dataset.measure, "ragged");
});

test("a page's grid is that page's fields, applied on the page element", () => {
  const { api, documentElement } = surfaceWith();
  const written = {};
  const page = {
    dataset: {},
    style: { setProperty: (name, value) => { written[name] = value; } },
    querySelectorAll: () => [],
  };
  api.applyPageGrid(page, { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64 }, 4);
  assert.equal(written["--body-columns"], "2");
  assert.equal(written["--body-gutter"], "24px");
  assert.equal(written["--body-w"], "657.64px");
  assert.deepEqual(documentElement.dataset ?? {}, {}, "the grid is not an edition-level property");
});

test("a one-column front draws one column at its own measure", () => {
  const { api } = surfaceWith();
  const written = {};
  const page = {
    dataset: {},
    style: { setProperty: (name, value) => { written[name] = value; } },
    querySelectorAll: () => [],
  };
  api.applyPageGrid(page, { columns: 1, column_w: 465, gutter: 0, measure_w: 465 }, 1);
  assert.equal(written["--body-columns"], "1");
  assert.equal(written["--body-gutter"], "0px");
  assert.equal(written["--body-w"], "465px");
});

test("a page with no grid is refused by number, not guessed", () => {
  const { api } = surfaceWith();
  assert.deepEqual(api.pagesWithoutGrid([{ number: 1, grid: {} }, { number: 2 }, { number: 3 }]), [2, 3]);
  assert.throws(() => api.applyPageGrid({ style: { setProperty() {} } }, undefined, 7), /page 7/);
  assert.deepEqual(api.pagesWithoutGrid([{ number: 1, grid: {} }]), []);
});
