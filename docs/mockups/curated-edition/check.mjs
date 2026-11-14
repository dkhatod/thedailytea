#!/usr/bin/env node
// Shared checker for the paged curated-edition mockups.
//   node check.mjs docs/mockups/curated-edition/magazine.html
// Loads the file in headless Chromium at 1440 x 900, runs both presets, visits every page,
// prints one table, and exits non-zero on any failure.
//
// What it relies on. A mockup marks its pages with these attributes only:
//   section[data-page="3"]  a page frame; its value is the number printed on the page.
//   [data-inset="t r b l"]  optional content-area inset in page px (default 28).
//   [data-air="intentional"]  optional: the cover and the lead opener may breathe.
//   section[data-feature="a1 e1"]  features printed on that page.
//   [data-note-for="a1"] a margin note; [data-pairing-id] a pairing line; [data-rundown-id] a row.
//   [data-ref-item] the element printing an item's page; [data-rundown-count] a printed count.
//   [data-block="a1:7"] a body block; [data-row] a list row; [data-fact] a numbers line.
//   [data-lead]/[data-role="cover"] the cover; [data-art-exempt] a narrow picture, with why.
//   [data-colour="none"] the chrome control; window.__mock.go(preset, i) renders a page.
import { pathToFileURL } from "node:url";
import { chromium } from "/Users/dkat/Documents/cs/thedailytea/frontend/node_modules/playwright/index.mjs";

const FILE = process.argv[2];
if (!FILE) {
  console.error("usage: node check.mjs <file.html>");
  process.exit(2);
}

// Fixed expectations. Not read from the page.
const IDS = ["a1", "a2", "a3", "a4", "a5", "a6", "a7", "e1", "e2", "v1", "v2", "v3", "v4", "v5", "m1", "m2", "m3", "u1", "u2"];
const PRESETS = [
  { id: "morning", features: 2 },
  { id: "weekend", features: 8 },
];
const WHOLE = { preset: "weekend", id: "a1", blocks: 19 };
const W = 1440;
const H = 900;
const GRID = 10;
const MIN_TEXT = 11;
const MIN_TEXT_ART = 10;
const FRAME_TOL = 1;
const OVERLAP_TOL = 2;
const HOLE_MAX = { w: 160, h: 120 };
const DEFAULT_INSET = [28, 28, 28, 28];

const rows = [];
const add = (id, ok, detail) => rows.push({ id, ok, detail });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W, height: H } });
await page.goto(pathToFileURL(FILE).href, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
await page.waitForTimeout(150);

const canGo = await page.evaluate(() => !!(window.__mock && window.__mock.go));
const noneOption = await page.evaluate(() => {
  const b = document.querySelector('[data-colour="none"]');
  if (b) b.click();
  return !!b;
});
await page.waitForTimeout(80);
// Read one page in page coordinates. Everything is divided by the spread's scale factor so
// the numbers are the sizes a 794 px page prints, whatever the stage is showing.
const measure = () =>
  page.evaluate(({ MIN_TEXT, MIN_TEXT_ART, DEFAULT_INSET }) => {
    const out = [];
    for (const el of document.querySelectorAll("[data-page]")) {
      const rect = el.getBoundingClientRect();
      if (!rect.width) continue;
      const scale = rect.width / el.offsetWidth;
      const rel = (r) => ({ x: (r.left - rect.left) / scale, y: (r.top - rect.top) / scale, w: r.width / scale, h: r.height / scale });
      const rangeOf = (node) => { const r = document.createRange(); r.selectNodeContents(node); return r.getBoundingClientRect(); };
      const inset = el.dataset.inset ? el.dataset.inset.split(/[\s,]+/).map(Number) : DEFAULT_INSET;
      const frame = { x: inset[3], y: inset[0], w: el.offsetWidth - inset[1] - inset[3], h: el.offsetHeight - inset[0] - inset[2] };
      const pageNo = el.dataset.page;
      const bodyEl = el.querySelector(".page-body");
      const bodyBottom = bodyEl ? rel(bodyEl.getBoundingClientRect()).y + rel(bodyEl.getBoundingClientRect()).h : frame.y + frame.h;
      const textEls = [], nodes = [], artBoxes = [], escaped = [], tiny = [];
      for (const node of el.querySelectorAll("*")) {
        const r = node.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const cs = getComputedStyle(node);
        if (cs.visibility === "hidden" || cs.display === "none") continue;
        const b = rel(r);
        const out = b.x < frame.x - 1 || b.y < frame.y - 1 || b.x + b.w > frame.x + frame.w + 1 || b.y + b.h > frame.y + frame.h + 1;
        if (out) escaped.push({ tag: node.tagName.toLowerCase(), cls: String(node.className).slice(0, 30), b: { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.w), h: Math.round(b.h) } });
        const own = [...node.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
        if (!own) continue;
        const size = parseFloat(cs.fontSize), mark = !!node.closest("[data-mark]");
        const limit = node.closest("figure, [data-art]") ? MIN_TEXT_ART : MIN_TEXT;
        if (size < limit - 0.01) tiny.push({ t: node.textContent.trim().slice(0, 24), size, limit });
        // one box per line fragment: a paragraph that breaks across columns has one box per column,
        // and columns are laid out beside each other, so a single element box would be a false overlap
        const eid = nodes.push(node) - 1;
        for (const q of (() => { const r = document.createRange(); r.selectNodeContents(node); return r.getClientRects(); })()) {
          if (!q.width || !q.height) continue;
          textEls.push({ eid, mark, t: node.textContent.trim().slice(0, 28), folio: !!node.closest(".folio"), ...rel(q) });
        }
      }
      for (const n of el.querySelectorAll("figure, img, [data-art]")) {
        const r = n.getBoundingClientRect();
        if (r.width && r.height) artBoxes.push(rel(r));
      }
      const overlaps = [];
      for (let i = 0; i < textEls.length; i++) {
        for (let j = i + 1; j < textEls.length; j++) {
          const a = textEls[i], c = textEls[j];
          if (a.eid === c.eid || nodes[a.eid].contains(nodes[c.eid]) || nodes[c.eid].contains(nodes[a.eid])) continue;
          const dx = Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x);
          const dy = Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y);
          if (dx > 2 && dy > 2) overlaps.push(`${a.t} / ${c.t} (${Math.round(dx)}x${Math.round(dy)})`);
        }
      }
      out.push({
        pageNo,
        bodyBottom,
        air: el.dataset.air === "intentional",
        feature: el.dataset.feature || "",
        frame,
        boxes: textEls.map(({ x, y, w, h }) => ({ x, y, w, h })).concat(artBoxes),
        escaped,
        tiny,
        overlaps,
        text: el.textContent,
        tboxes: textEls.filter((t) => !t.folio),
        headings: [...el.querySelectorAll("h1, h2, h3, h4")].filter((n) => !n.closest("figure")).map((n) => ({ t: n.textContent.trim().slice(0, 28), ...rel(n.getBoundingClientRect()) })),
        notes: [...el.querySelectorAll("[data-note-for]")].map((n) => ({ id: n.dataset.noteFor, text: n.textContent.replace(/\s+/g, " ").trim() })),
        rows: [...el.querySelectorAll("[data-row]")].map((n) => {
          const rr = rel(n.getBoundingClientRect());
          const textRight = [...n.querySelectorAll("*")]
            .filter((k) => [...k.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()))
            .reduce((m, k) => Math.max(m, rel(rangeOf(k)).x + rel(rangeOf(k)).w), 0);
          return { right: rr.x + rr.w, textRight };
        }),
        rundown: [...el.querySelectorAll("[data-rundown-id]")].map((n) => n.dataset.rundownId),
        pairing: [...el.querySelectorAll("[data-pairing-id]")].map((n) => n.dataset.pairingId),
        counts: [...el.querySelectorAll("[data-rundown-count]")].map((n) => n.textContent.trim()),
        facts: [...el.querySelectorAll("[data-fact]")].map((n) => ({ k: n.dataset.fact, t: n.textContent.replace(/\s+/g, " ").trim() })),
        lead: el.dataset.lead || "",
        role: el.dataset.role || "",
        tinted: (() => {
          const bad = [];
          const sat = (c) => { const v = (c.match(/[\d.]+/g) || []).map(Number); if (v.length < 3 || (v.length > 3 && v[3] === 0)) return 0; const mx = Math.max(v[0], v[1], v[2]), mn = Math.min(v[0], v[1], v[2]); return mx ? (mx - mn) / mx : 0; };
          for (const n of [el, ...el.querySelectorAll("*")]) {
            if (n.closest("figure, [data-art]")) continue;
            const cs = getComputedStyle(n);
            for (const [prop, v] of [["text", cs.color], ["background", cs.backgroundColor]]) if (sat(v) >= 0.05) bad.push(`${prop} ${v} on ${n.tagName.toLowerCase()}`);
          }
          return bad;
        })(),
        rules: [...el.querySelectorAll("*")].filter((n) => !n.closest("figure")).flatMap((n) => {
          const cs = getComputedStyle(n), r = rel(n.getBoundingClientRect()), out = [];
          const bt = parseFloat(cs.borderTopWidth), bb = parseFloat(cs.borderBottomWidth);
          const solid = (c) => !/\(\s*0?\s*,\s*0?\s*\)$|^transparent$/.test(c.replace(/rgba\(([^,]+,[^,]+,[^,]+),\s*0\)/, "rgba($1, 0)").trim()) && !/rgba\([^)]*,\s*0\)$/.test(c);
          if (bt >= 0.5 && r.w > 100 && solid(cs.borderTopColor)) out.push({ x: r.x, y: r.y, w: r.w, h: bt });
          if (bb >= 0.5 && r.w > 100 && solid(cs.borderBottomColor)) out.push({ x: r.x, y: r.y + r.h - bb, w: r.w, h: bb });
          if (r.h <= 2 && r.w > 100) out.push({ x: r.x, y: r.y, w: r.w, h: r.h });
          return out;
        }),
        narrowArt: [...el.querySelectorAll("figure")].filter((f) => !f.closest("[data-art-exempt]")).map((f) => {
          const parent = f.parentElement;
          const pw = parent.clientWidth - parseFloat(getComputedStyle(parent).paddingLeft) - parseFloat(getComputedStyle(parent).paddingRight);
          return { w: rel(f.getBoundingClientRect()).w, cell: pw, label: (f.querySelector("figcaption span") || {}).textContent || "" };
        }),
        refs: [...el.querySelectorAll("[data-ref-item]")].map((n) => ({ id: n.dataset.refItem, printed: n.textContent.trim() })),
        blocks: [...el.querySelectorAll("[data-block]")].map((n) => n.dataset.block),
      });
    }
    return out;
  }, { MIN_TEXT, MIN_TEXT_ART, DEFAULT_INSET });

const largestHole = (pg) => {
  const cols = Math.max(1, Math.floor(pg.frame.w / GRID));
  const rowsN = Math.max(1, Math.floor(pg.frame.h / GRID));
  const filled = new Uint8Array(cols * rowsN);
  for (const b of pg.boxes) {
    const [c0, r0] = [Math.max(0, Math.floor((b.x - pg.frame.x) / GRID)), Math.max(0, Math.floor((b.y - pg.frame.y) / GRID))];
    const [c1, r1] = [Math.min(cols, Math.ceil((b.x + b.w - pg.frame.x) / GRID)), Math.min(rowsN, Math.ceil((b.y + b.h - pg.frame.y) / GRID))];
    for (let r = r0; r < r1; r++) for (let c = c0; c < c1; c++) filled[r * cols + c] = 1;
  }
  const hgt = new Array(cols).fill(0);
  let best = { w: 0, h: 0, x: 0, y: 0 };
  for (let r = 0; r < rowsN; r++) {
    for (let c = 0; c < cols; c++) hgt[c] = filled[r * cols + c] ? 0 : hgt[c] + 1;
    const stack = [];
    for (let c = 0; c <= cols; c++) {
      const cur = c === cols ? -1 : hgt[c];
      while (stack.length && hgt[stack[stack.length - 1]] >= cur) {
        const hh = hgt[stack.pop()], left = stack.length ? stack[stack.length - 1] + 1 : 0, ww = c - left;
        if (ww * hh > (best.w / GRID) * (best.h / GRID)) best = { w: ww * GRID, h: hh * GRID, x: pg.frame.x + left * GRID, y: pg.frame.y + (r - hh + 1) * GRID };
      }
      if (c < cols) stack.push(c);
    }
  }
  return best;
};

const go = async (preset, index) => {
  if (canGo) await page.evaluate(([p, i]) => window.__mock.go(p, i), [preset, index]);
  else {
    await page.click(`[data-preset="${preset}"]`);
    for (let k = 0; k < index; k++) await page.click("#next");
  }
  await page.waitForTimeout(60);
};

const perPreset = {};
for (const preset of PRESETS) {
  const seen = new Map();
  const order = [];
  for (let i = 0; i < 40; i++) {
    await go(preset.id, i);
    const pages = await measure();
    const fresh = pages.filter((p) => !seen.has(p.pageNo));
    if (!fresh.length && i > 0) break;
    for (const pg of fresh) seen.set(pg.pageNo, pg), order.push(pg);
  }
  perPreset[preset.id] = order;
  const featureIds = new Set(), rundownIds = new Set();
  for (const pg of order) {
    for (const id of pg.feature.split(/\s+/).filter(Boolean)) featureIds.add(id);
    for (const id of pg.rundown) rundownIds.add(id);
  }
  perPreset[preset.id + ":ids"] = { featureIds, rundownIds };

  add(`features ${preset.id}`, featureIds.size === preset.features, `${featureIds.size} features, expected ${preset.features}`);
  for (const pg of order) {
    const hole = largestHole(pg);
    const bad = !pg.air && hole.w > HOLE_MAX.w && hole.h > HOLE_MAX.h;
    add(`hole p${pg.pageNo} ${preset.id}`, !bad, `${hole.w}x${hole.h} at ${Math.round(hole.x)},${Math.round(hole.y)}${pg.air ? " (air)" : ""}`);
  }
}

// Document, frame, overlap, type, junk across every page of both presets.
const all = [...perPreset.morning, ...perPreset.weekend];
const scroll = await page.evaluate(([w, h]) => document.documentElement.scrollWidth <= w && document.documentElement.scrollHeight <= h, [W, H]);
add("scroll", scroll, "document does not scroll");
const escapes = all.flatMap((pg) => pg.escaped.map((e) => `p${pg.pageNo} ${e.tag}.${e.cls} ${e.b.x},${e.b.y} ${e.b.w}x${e.b.h}`));
const overlaps = all.flatMap((pg) => pg.overlaps.map((o) => `p${pg.pageNo} ${o}`));
add("frame", !escapes.length, escapes.slice(0, 3).join(" | ") || "nothing leaves the content area");
add("overlap", !overlaps.length, overlaps.slice(0, 3).join(" | ") || "no two text boxes collide");
const tiny = all.flatMap((pg) => pg.tiny.map((t) => `p${pg.pageNo} "${t.t}" ${t.size}px`));
add("type", !tiny.length, tiny.slice(0, 3).join(" | ") || "no text under 11 px");
const junkText = all.map((pg) => pg.text).join("\n");
const junk = junkText.match(/null|undefined|NaN|\[object|<[a-zA-Z]|data-/g);
add("junk", !junk, junk ? `found ${junk.length}: ${[...new Set(junk)].join(", ")}` : "no stray values or raw markup");
// refs: every printed page number on a cover or contents must be the page the item is on.
const allRefs = [];
const badRefs = [];
for (const preset of PRESETS) {
  const pages = perPreset[preset.id];
  const where = new Map();
  for (const pg of pages) for (const id of [...pg.feature.split(/\s+/).filter(Boolean), ...pg.rundown]) if (!where.has(id)) where.set(id, pg.pageNo);
  for (const pg of pages) for (const ref of pg.refs) {
    allRefs.push(ref);
    const actual = where.get(ref.id) ?? null;
    if (actual === null) badRefs.push(`${preset.id}: ${ref.id} is not printed anywhere`);
    else if (String(parseInt(ref.printed, 10)) !== String(actual)) badRefs.push(`${preset.id}: ${ref.id} says "${ref.printed}" but prints on ${actual}`);
  }
}
add("refs", allRefs.length > 0 && !badRefs.length, badRefs.slice(0, 3).join(" | ") || `${allRefs.length} page numbers agree`);
// whole: one long article's body blocks, printed once, in order, in its preset.
const blocks = perPreset[WHOLE.preset].flatMap((pg) => pg.blocks).filter((b) => b.startsWith(WHOLE.id + ":"));
const want = Array.from({ length: WHOLE.blocks }, (_, i) => `${WHOLE.id}:${i}`);
add("whole", JSON.stringify(blocks) === JSON.stringify(want), `${blocks.length} blocks, expected ${WHOLE.blocks} in order`);
// reasons: every margin note explains the item it names, and only that item's reasons print.
const mat = await page.evaluate(() => window.MATERIAL);
const sentences = (preset, id) => {
  const f = mat.presets[preset].features.find((x) => x.id === id);
  if (!f) return null;
  const says = f.reasons.map(([code, params]) => Object.entries(params).reduce((txt, [k, v]) => txt.split("{" + k + "}").join(String(v)), mat.reasonText[code].says));
  return [...new Set(says)];
};
const badNotes = [];
for (const preset of PRESETS) {
  const pages = perPreset[preset.id];
  const notes = pages.flatMap((pg) => pg.notes.map((n) => ({ ...n, page: pg.pageNo })));
  for (const note of notes) {
    const says = sentences(preset.id, note.id);
    const hits = says ? says.filter((x) => note.text.includes(x)).length : -1;
    if (hits !== 1) badNotes.push(`${preset.id} p${note.page}: ${note.id} ${says ? `says "${note.text.slice(0, 42)}" (${hits} own)` : "is not a feature"}`);
  }
  for (const f of mat.presets[preset.id].features) {
    const [want, got] = [sentences(preset.id, f.id).length, notes.filter((n) => n.id === f.id).length];
    if (want !== got) badNotes.push(`${preset.id}: ${f.id} has ${got} notes for ${want} reasons`);
  }
}
add("reasons", !badNotes.length, badNotes.slice(0, 3).join(" | ") || "every note prints one item's own reasons");
// orphan: a heading may not be the last text block in its column.
const orphans = [];
for (const pg of all) {
  for (const h of pg.headings) {
    const below = pg.boxes.some((b) => {
      const near = b.y >= h.y + h.h - 2 && b.y <= h.y + h.h + 120;
      return near && Math.min(b.x + b.w, h.x + h.w) - Math.max(b.x, h.x) > Math.min(h.w, b.w) * 0.5;
    });
    if (!below) orphans.push(`p${pg.pageNo} "${h.t}"`);
  }
}
add("orphan", !orphans.length, orphans.slice(0, 3).join(" | ") || "no heading ends a column");
// air: only the cover and the lead opener may breathe, and never with a void at the foot.
const badAir = [];
for (const preset of PRESETS) {
  const airPages = perPreset[preset.id].filter((pg) => pg.air);
  if (airPages.length > 2) badAir.push(`${preset.id} has ${airPages.length} air pages`);
  for (const pg of airPages) {
    const hole = largestHole(pg);
    const atFoot = hole.y + hole.h >= pg.bodyBottom - GRID && hole.w >= pg.frame.w - GRID && hole.h > 160;
    if (atFoot) badAir.push(`${preset.id} p${pg.pageNo} void ${hole.w}x${hole.h} at the foot`);
  }
}
add("air", !badAir.length, badAir.slice(0, 3).join(" | ") || "air is on the cover and the lead opener only");
// edge: a list row's right-most text ends at the row's rule, not past it.
const rowsAll = all.flatMap((pg) => pg.rows.map((r) => ({ ...r, page: pg.pageNo })));
const overRows = rowsAll.filter((r) => r.textRight > r.right + 1);
const worstRow = rowsAll.reduce((m, r) => Math.max(m, r.textRight - r.right), -999);
add("edge", rowsAll.length > 0 && !overRows.length, `${rowsAll.length} rows, worst ${Math.round(worstRow)}px past the rule`);

const dupes = junkText.match(/([A-Z][^,.;:()\n]{2,40}), \1/g);
add("dup", !dupes, dupes ? `repeats: ${[...new Set(dupes)].slice(0, 3).join(" | ")}` : "no repeated name");
// rule: no text box may sit on a horizontal rule.
const onRules = [];
for (const pg of all) {
  for (const t of pg.tboxes) {
    for (const r of pg.rules) {
      const dx = Math.min(t.x + t.w, r.x + r.w) - Math.max(t.x, r.x);
      const dy = Math.min(t.y + t.h, r.y + r.h) - Math.max(t.y, r.y);
      if (dx > 0.5 && dy > 0.5) onRules.push(`p${pg.pageNo} "${t.t.slice(0, 18)}" on a rule at y${Math.round(r.y)}`);
    }
  }
}
add("rule", !onRules.length, onRules.slice(0, 3).join(" | ") || "no text touches a rule");
// numbers: the three counted facts, fixed here and not read from the page.
const facts = {};
for (const pg of all) for (const n of pg.facts) facts[n.k] = n.t;
const factBad = [];
const has = (k, ...b) => b.every((x) => String(facts[k] || "").includes(x));
if (!has("longest", "Sharpening stream (live replay)", "122")) factBad.push(`longest: ${facts.longest || "missing"}`);
if (!has("shortest", "Open thread: what are you reading this week?", "1 ")) factBad.push(`shortest: ${facts.shortest || "missing"}`);
if (!has("all", "7", "7", "3", "2")) factBad.push(`all: ${facts.all || "missing"}`);
add("numbers", !factBad.length, factBad.slice(0, 3).join(" | ") || "longest, shortest and the pool counts agree");
// touch: two text boxes on one line closer than 8 px without overlapping. Marks and inline
// runs inside one sentence are one text, so they are not counted.
const near = [];
for (const pg of all) {
  const t = pg.tboxes;
  for (let i = 0; i < t.length; i++) {
    for (let j = i + 1; j < t.length; j++) {
      const a = t[i], b = t[j];
      if (a.eid === b.eid || a.mark || b.mark) continue;
      const sameLine = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) >= Math.min(a.h, b.h) * 0.5;
      const gap = Math.max(a.x, b.x) - Math.min(a.x + a.w, b.x + b.w);
      if (sameLine && gap > 0 && gap < 8) near.push(`p${pg.pageNo} ${Math.round(gap)}px: "${a.t.slice(0, 12)}" / "${b.t.slice(0, 14)}"`);
    }
  }
}
add("touch", !near.length, near.slice(0, 3).join(" | ") || "no two texts on a line are under 8 px apart");

// leadrepeat: the cover prints the lead once, as the lead.
const leadBad = [];
for (const preset of PRESETS) {
  const cover = perPreset[preset.id].find((pg) => pg.role === "cover");
  if (!cover) leadBad.push(`${preset.id}: no page is marked data-role="cover"`);
  else if (!cover.lead) leadBad.push(`${preset.id}: the cover does not mark data-lead`);
  else if (cover.refs.some((r) => r.id === cover.lead)) leadBad.push(`${preset.id}: the cover lists the lead ${cover.lead} in its feature list`);
}
add("leadrepeat", !leadBad.length, leadBad.slice(0, 3).join(" | ") || "the lead is printed once");

// once: features, pairing lines and rundown lines cover the 19 items, and the printed count agrees.
const onceBad = [];
for (const preset of PRESETS) {
  const pages = perPreset[preset.id];
  const feats = new Set(pages.flatMap((pg) => pg.feature.split(/\s+/).filter(Boolean)));
  const pairs = new Set(pages.flatMap((pg) => pg.pairing));
  const run = new Set(pages.flatMap((pg) => pg.rundown));
  const union = new Set([...feats, ...pairs, ...run]);
  const twice = IDS.filter((id) => [feats, pairs, run].filter((g) => g.has(id)).length > 1);
  const missing = IDS.filter((id) => !union.has(id));
  if (union.size !== IDS.length || twice.length || missing.length) onceBad.push(`${preset.id}: ${union.size} of 19, twice ${twice.join(",") || "-"}, missing ${missing.join(",") || "-"}`);
  const counts = [...new Set(pages.flatMap((pg) => pg.counts))];
  for (const c of counts) {
    const n = parseInt(String(c).match(/\d+/)?.[0] ?? "NaN", 10);
    if (n !== run.size) onceBad.push(`${preset.id}: prints "${c}" but has ${run.size} rundown lines`);
  }
  if (!counts.length) onceBad.push(`${preset.id}: no [data-rundown-count] printed`);
}
add("once", !onceBad.length, onceBad.slice(0, 3).join(" | ") || "19 items, each once, counts agree");

// colour: with the colour off, a page prints white, black or a grey.
const tinted = all.flatMap((pg) => pg.tinted.map((t) => `p${pg.pageNo} ${t}`));
add("colour", noneOption && !tinted.length, noneOption ? tinted.slice(0, 3).join(" | ") || "no colour on any page" : "no [data-colour=\"none\"] control");

// picfill: a picture fills its cell, or says why it may not.
const narrow = all.flatMap((pg) => pg.narrowArt.map((a) => ({ ...a, page: pg.pageNo }))).filter((a) => a.w < a.cell * 0.95);
add("picfill", !narrow.length, narrow.slice(0, 3).map((a) => `p${a.page} ${Math.round(a.w)} of ${Math.round(a.cell)} ("${a.label}")`).join(" | ") || "every picture fills its cell");
await browser.close();

const pad = (s, n) => String(s).padEnd(n);
console.log(`${FILE}\n` + pad("check", 26) + pad("result", 8) + "detail");
for (const r of rows) console.log(pad(r.id, 26) + pad(r.ok ? "ok" : "FAIL", 8) + r.detail);
const failed = rows.filter((r) => !r.ok);
console.log(`\n${failed.length} failure${failed.length === 1 ? "" : "s"} over ${perPreset.morning.length} morning + ${perPreset.weekend.length} weekend pages`);
process.exit(failed.length ? 1 : 0);
