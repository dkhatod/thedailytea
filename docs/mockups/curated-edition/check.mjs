#!/usr/bin/env node
// Shared checker for the paged curated-edition mockups.
//   node check.mjs docs/mockups/curated-edition/magazine.html
//   node check.mjs docs/mockups/curated-edition/edition.html
// Loads the file in headless Chromium at 1440 x 900, runs every edition it offers, visits every
// page, prints one table, and exits non-zero on any failure.
//
// What it relies on. A mockup marks its pages with these attributes only:
//   section[data-page="3"]  a page frame; its value is the number printed on the page.
//   [data-inset="t r b l"]  optional content-area inset in page px (default 28).
//   [data-air="intentional"]  optional: the cover and the lead opener may breathe.
//   [data-finding="..."]  optional: a page whose failure is a recorded result, not a pass.
//   section[data-feature="a1 e1"]  features printed on that page.
//   [data-note-for="a1"] a margin note; [data-pairing-id] a pairing line; [data-rundown-id] a row.
//   [data-ref-item] the element printing an item's page; [data-rundown-count] a printed count.
//   [data-block="a1:7"] a body block; [data-row] a list row; [data-fact] a numbers line.
//   [data-lead]/[data-role="cover"] the cover; [data-art-exempt] a narrow picture, with why.
//   [data-colour="none"] the chrome control; window.__mock.go(edition, i) renders a page.
//   [data-strip="text"] [data-cell]  the flow's strips; window.FIT_REPORT the flow's own record.
import { pathToFileURL } from "node:url";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { chromium } from "/Users/dkat/Documents/cs/thedailytea/frontend/node_modules/playwright/index.mjs";

const FILE = process.argv[2];
if (!FILE) {
  console.error("usage: node check.mjs <file.html>");
  process.exit(2);
}

const W = 1440;
const H = 900;
const GRID = 10;
const MIN_TEXT = 11;
const MIN_TEXT_ART = 10;
const HOLE_MAX = { w: 160, h: 120 };
const DEFAULT_INSET = [28, 28, 28, 28];
const LINE = 24;
const SCALE = [6, 12, 24, 48];

const rows = [];
const add = (id, ok, detail) => rows.push({ id, ok, detail });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W, height: H } });
await page.goto(pathToFileURL(FILE).href, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => (window.__mock && window.__mock.ready) || null);
await page.waitForTimeout(250);

const canGo = await page.evaluate(() => !!(window.__mock && window.__mock.go));
const noneOption = await page.evaluate(() => {
  const b = document.querySelector('[data-colour="none"]');
  if (b) b.click();
  return !!b;
});
await page.waitForTimeout(80);

// What the page under test says about its own material. The checker never reads an expected
// number from a rendered page: it reads the fixture and computes from it.
const model = await page.evaluate(() => {
  const out = {};
  const M = window.MATERIAL;
  if (M) {
    Object.keys(M.presets).forEach((k) => {
      const p = M.presets[k];
      out[k] = {
        key: k, label: p.label, lead: p.lead, features: p.features, groups: M.groups,
        items: M.items, favourites: M.favourites, reasonText: M.reasonText, extent: p.extent, statement: p.statement,
      };
    });
  }
  const D = window.DAYS;
  if (D) {
    Object.keys(D.days).forEach((k) => {
      const d = D.days[k];
      out[k] = {
        key: k, label: d.label, lead: d.lead, features: d.features, groups: d.groups,
        items: d.items, favourites: D.favourites, reasonText: D.reasonText, extent: d.extent, statement: d.statement,
      };
    });
  }
  const keys = window.__mock && window.__mock.editions
    ? window.__mock.editions.map((e) => e.key)
    : window.__mock && window.__mock.desk ? Object.keys(window.__mock.desk) : [];
  return { keys, editions: out, flow: !!(window.__mock && window.__mock.editions), report: window.FIT_REPORT || null };
});
const EDITIONS = model.keys.filter((k) => model.editions[k]).map((k) => model.editions[k]);
if (!EDITIONS.length) {
  console.error("no edition found: the page must expose window.__mock.go and its material");
  process.exit(2);
}

const itemOf = (ed, id) => ed.items[id] || {};
const allIds = (ed) => Object.keys(ed.items);
const featureIds = (ed) => ed.features.map((f) => f.id);
const sentences = (ed, id) => {
  const f = ed.features.find((x) => x.id === id);
  if (!f) return null;
  return [...new Set(f.reasons.map(([code, params]) =>
    Object.entries(params || {}).reduce((txt, [k, v]) => txt.split("{" + k + "}").join(String(v)), ed.reasonText[code].says)))];
};
function lengthOf(it) {
  if (it.kind === "upcoming") return it.when || "";
  if (["album", "track", "podcast"].includes(it.kind)) return `${it.minutes} min to listen`;
  if (["episode", "video"].includes(it.kind)) return `${it.minutes} min to watch`;
  return `${it.minutes} min read`;
}
function numbersOf(ed) {
  const ids = allIds(ed);
  const timed = ids.filter((id) => ed.items[id].minutes != null);
  const longest = timed.reduce((a, b) => (ed.items[b].minutes > ed.items[a].minutes ? b : a), timed[0]);
  const shortest = timed.reduce((a, b) => (ed.items[b].minutes < ed.items[a].minutes ? b : a), timed[0]);
  const counts = ed.groups.map((g) => `${g.items.length} ${g.label.toLowerCase()}`);
  return {
    longest: `${ed.items[longest].title}, ${ed.items[longest].minutes} min`,
    shortest: `${ed.items[shortest].title}, ${ed.items[shortest].minutes} min`,
    all: counts.join(", "),
  };
}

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
      const inset = el.dataset.inset ? el.dataset.inset.split(/[\s,]+/).map(Number) : DEFAULT_INSET;
      const frame = { x: inset[3], y: inset[0], w: el.offsetWidth - inset[1] - inset[3], h: el.offsetHeight - inset[0] - inset[2] };
      const pageNo = el.dataset.page;
      const bodyEl = el.querySelector(".page-body");
      const bodyRect = bodyEl ? rel(bodyEl.getBoundingClientRect()) : null;
      const bodyBottom = bodyEl ? rel(bodyEl.getBoundingClientRect()).y + rel(bodyEl.getBoundingClientRect()).h : frame.y + frame.h;
      const textEls = [], nodes = [], artBoxes = [], escaped = [], tiny = [], elBoxes = [];
      for (const node of el.querySelectorAll("*")) {
        const r = node.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const cs = getComputedStyle(node);
        if (cs.visibility === "hidden" || cs.display === "none") continue;
        const b = rel(r);
        const out2 = b.x < frame.x - 1 || b.y < frame.y - 1 || b.x + b.w > frame.x + frame.w + 1 || b.y + b.h > frame.y + frame.h + 1;
        if (out2) escaped.push({ tag: node.tagName.toLowerCase(), cls: String(node.className).slice(0, 30), b: { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.w), h: Math.round(b.h) } });
        const own = [...node.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
        if (!own) continue;
        const size = parseFloat(cs.fontSize), mark = !!node.closest("[data-mark]");
        const limit = node.closest("figure, [data-art]") ? MIN_TEXT_ART : MIN_TEXT;
        if (size < limit - 0.01) tiny.push({ t: node.textContent.trim().slice(0, 24), size, limit });
        const eid = nodes.push(node) - 1;
        const frags = [];
        for (const q of (() => { const r = document.createRange(); r.selectNodeContents(node); return r.getClientRects(); })()) {
          if (!q.width || !q.height) continue;
          const f = { eid, mark, t: node.textContent.trim().slice(0, 28), folio: !!node.closest(".folio"), ...rel(q) };
          textEls.push(f);
          frags.push(f);
        }
        if (frags.length) {
          elBoxes.push({
            eid,
            t: node.textContent.trim().slice(0, 20),
            x: Math.min(...frags.map((f) => f.x)),
            y: Math.min(...frags.map((f) => f.y)),
            w: Math.max(...frags.map((f) => f.x + f.w)) - Math.min(...frags.map((f) => f.x)),
            h: Math.max(...frags.map((f) => f.y + f.h)) - Math.min(...frags.map((f) => f.y)),
            folio: !!node.closest(".folio"),
          });
        }
      }
      for (const n of el.querySelectorAll("figure, img, [data-art]")) {
        const r = n.getBoundingClientRect();
        if (r.width && r.height) artBoxes.push(rel(r));
      }
      const flowBoxes = [];
      for (const node of el.querySelectorAll(".flow > *, .page-body > *:not(.flow)")) {
        const r = node.getBoundingClientRect();
        if (r.width && r.height) flowBoxes.push(rel(r));
      }
      const blocks = [];
      for (const node of el.querySelectorAll("*")) {
        const cs = getComputedStyle(node);
        if (!/^(block|flex|grid|list-item|table)$/.test(cs.display)) continue;
        if ([...node.children].some((c) => /^(block|flex|grid|list-item|table)$/.test(getComputedStyle(c).display))) continue;
        const r = node.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        if (node.closest(".folio")) continue;
        blocks.push({ t: (node.textContent || node.tagName).trim().slice(0, 20), ...rel(r) });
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
      // the flow's strips
      const strips = [...el.querySelectorAll("[data-strip]")].map((s) => {
        const sr = rel(s.getBoundingClientRect());
        const kind = s.dataset.strip;
        let cols = null, cells = null;
        if (kind === "text") {
          const c = s.querySelector("[data-text-cols]");
          if (c) {
            const cr = rel(c.getBoundingClientRect());
            const mid = cr.x + cr.w / 2;
            const lines = [...c.querySelectorAll("p, h3, blockquote, li")].flatMap((n) =>
              [...(function () { const r = document.createRange(); r.selectNodeContents(n); return r.getClientRects(); })()]
                .filter((q) => q.width && q.height).map((q) => rel(q)));
            const left = lines.filter((q) => q.x + q.w / 2 < mid);
            const right = lines.filter((q) => q.x + q.w / 2 >= mid);
            const hOf = (ls) => (ls.length ? Math.max(...ls.map((q) => q.y + q.h)) - cr.y : 0);
            cols = { left: hOf(left), right: hOf(right), top: cr.y, h: cr.h };
          }
        }
        if (kind === "notices" || kind === "notes") {
          cells = [...s.querySelectorAll("[data-cell], .note")].map((c) => {
            const cr = rel(c.getBoundingClientRect());
            const inner = [...c.querySelectorAll("*")].filter((n) => {
              const r = n.getBoundingClientRect();
              return r.width && r.height && !n.closest("figure");
            });
            const last = inner.reduce((m, n) => Math.max(m, rel(n.getBoundingClientRect()).y + rel(n.getBoundingClientRect()).h), cr.y);
            return last - cr.y;
          });
        }
        return { kind, y: sr.y, h: sr.h, cols, cells };
      });
      out.push({
        pageNo,
        bodyBottom,
        contentTop: bodyRect ? bodyRect.y : frame.y,
        contentBottom: bodyRect ? bodyRect.y + bodyRect.h : frame.y + frame.h,
        air: el.dataset.air === "intentional",
        finding: el.dataset.finding || "",
        feature: el.dataset.feature || "",
        frame,
        boxes: textEls.map(({ x, y, w, h }) => ({ x, y, w, h })).concat(artBoxes),
        contentBoxes: textEls.filter((t) => !t.folio).map(({ x, y, w, h }) => ({ x, y, w, h })).concat(artBoxes),
        escaped,
        tiny,
        overlaps,
        text: el.textContent,
        tboxes: textEls.filter((t) => !t.folio),
        elBoxes,
        flowBoxes,
        blocks,
        headings: [...el.querySelectorAll("h1, h2, h3, h4")].filter((n) => !n.closest("figure")).map((n) => ({ t: n.textContent.trim().slice(0, 28), ...rel(n.getBoundingClientRect()) })),
        notes: [...el.querySelectorAll("[data-note-for]")].map((n) => ({ id: n.dataset.noteFor, text: n.textContent.replace(/\s+/g, " ").trim() })),
        rows: [...el.querySelectorAll("[data-row]")].map((n) => {
          const rr = rel(n.getBoundingClientRect());
          const textRight = [...n.querySelectorAll("*")]
            .filter((k) => [...k.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()))
            .reduce((m, k) => {
              const r = rel((() => { const g = document.createRange(); g.selectNodeContents(k); return g.getBoundingClientRect(); })());
              return Math.max(m, r.x + r.w);
            }, 0);
          return { right: rr.x + rr.w, textRight };
        }),
        rundown: [...el.querySelectorAll("[data-rundown-id]")].map((n) => n.dataset.rundownId),
        pairing: [...el.querySelectorAll("[data-pairing-id]")].map((n) => n.dataset.pairingId),
        counts: [...el.querySelectorAll("[data-rundown-count]")].map((n) => n.textContent.trim()),
        facts: [...el.querySelectorAll("[data-fact]")].map((n) => ({ k: n.dataset.fact, t: n.textContent.replace(/\s+/g, " ").trim() })),
        lead: el.dataset.lead || "",
        role: el.dataset.role || "",
        strips,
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
          const cs = getComputedStyle(n), r = rel(n.getBoundingClientRect()), out2 = [];
          const bt = parseFloat(cs.borderTopWidth), bb = parseFloat(cs.borderBottomWidth);
          const solid = (c) => !/\(\s*0?\s*,\s*0?\s*\)$|^transparent$/.test(c.replace(/rgba\(([^,]+,[^,]+,[^,]+),\s*0\)/, "rgba($1, 0)").trim()) && !/rgba\([^)]*,\s*0\)$/.test(c);
          if (bt >= 0.5 && r.w > 100 && solid(cs.borderTopColor)) out2.push({ x: r.x, y: r.y, w: r.w, h: bt });
          if (bb >= 0.5 && r.w > 100 && solid(cs.borderBottomColor)) out2.push({ x: r.x, y: r.y + r.h - bb, w: r.w, h: bb });
          if (r.h <= 2 && r.w > 100) out2.push({ x: r.x, y: r.y, w: r.w, h: r.h });
          return out2;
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

const largestHole = (pg, floorY) => {
  const top = pg.frame.y;
  const bot = floorY == null ? pg.frame.y + pg.frame.h : floorY;
  const cols = Math.max(1, Math.floor(pg.frame.w / GRID));
  const rowsN = Math.max(1, Math.floor((bot - top) / GRID));
  const filled = new Uint8Array(cols * rowsN);
  for (const b of pg.boxes) {
    const [c0, r0] = [Math.max(0, Math.floor((b.x - pg.frame.x) / GRID)), Math.max(0, Math.floor((b.y - top) / GRID))];
    const [c1, r1] = [Math.min(cols, Math.ceil((b.x + b.w - pg.frame.x) / GRID)), Math.min(rowsN, Math.ceil((b.y + b.h - top) / GRID))];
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
        if (ww * hh > (best.w / GRID) * (best.h / GRID)) best = { w: ww * GRID, h: hh * GRID, x: pg.frame.x + left * GRID, y: top + (r - hh + 1) * GRID };
      }
      if (c < cols) stack.push(c);
    }
  }
  return best;
};

const go = async (key, index) => {
  if (canGo) await page.evaluate(([p, i]) => window.__mock.go(p, i), [key, index]);
  else {
    await page.click(`[data-preset="${key}"]`);
    for (let k = 0; k < index; k++) await page.click("#next");
  }
  await page.waitForTimeout(60);
};

const perEdition = {};
const reports = {};
for (const ed of EDITIONS) {
  const seen = new Map();
  const order = [];
  for (let i = 0; i < 60; i++) {
    await go(ed.key, i);
    const pages = await measure();
    const fresh = pages.filter((p) => !seen.has(p.pageNo));
    if (!fresh.length && i > 0) break;
    for (const pg of fresh) seen.set(pg.pageNo, pg), order.push(pg);
  }
  perEdition[ed.key] = order;
  reports[ed.key] = await page.evaluate((k) => (window.FIT_REPORT && window.FIT_REPORT[k]) || null, ed.key);
}

/* ---------- per-edition facts ---------- */
for (const ed of EDITIONS) {
  const pages = perEdition[ed.key];
  const feats = new Set(), run = new Set();
  for (const pg of pages) {
    for (const id of pg.feature.split(/\s+/).filter(Boolean)) feats.add(id);
    for (const id of pg.rundown) run.add(id);
  }
  add(`features ${ed.key}`, feats.size === ed.features.length, `${feats.size} features, expected ${ed.features.length}`);
  const last = pages[pages.length - 1];
  for (const pg of pages) {
    const isLast = pg === last;
    const rec = (reports[ed.key] || []).find((r) => String(r.page) === String(pg.pageNo));
    const slack = rec ? rec.slack : 0;
    const finding = !!pg.finding;
    const floor = isLast ? null : pg.frame.y + pg.frame.h - Math.max(0, slack);
    const hole = largestHole(pg, floor);
    const bad = !pg.air && !finding && !isLast && hole.w > HOLE_MAX.w && hole.h > HOLE_MAX.h;
    add(`hole p${pg.pageNo} ${ed.key}`, !bad, `${hole.w}x${hole.h} at ${Math.round(hole.x)},${Math.round(hole.y)}${pg.air ? " (air)" : ""}${finding ? " (finding)" : ""}`);
  }
}

const all = EDITIONS.flatMap((ed) => perEdition[ed.key]);
const scroll = await page.evaluate(([w, h]) => document.documentElement.scrollWidth <= w && document.documentElement.scrollHeight <= h, [W, H]);
add("scroll", scroll, "document does not scroll");
const escapes = all.flatMap((pg) => pg.escaped.map((e) => `p${pg.pageNo} ${e.tag}.${e.cls} ${e.b.x},${e.b.y} ${e.b.w}x${e.b.h}`));
const overlaps = all.flatMap((pg) => pg.overlaps.map((o) => `p${pg.pageNo} ${o}`));
add("frame", !escapes.length, escapes.slice(0, 3).join(" | ") || "nothing leaves the content area");
add("overlap", !overlaps.length, overlaps.slice(0, 3).join(" | ") || "no two text boxes collide");
const tiny = all.flatMap((pg) => pg.tiny.map((t) => `p${pg.pageNo} "${t.t}" ${t.size}px`));
add("type", !tiny.length, tiny.slice(0, 3).join(" | ") || `no text under ${MIN_TEXT} px`);
const junkText = all.map((pg) => pg.text).join("\n");
const junk = junkText.match(/null|undefined|NaN|\[object|<[a-zA-Z]|data-/g);
add("junk", !junk, junk ? `found ${junk.length}: ${[...new Set(junk)].join(", ")}` : "no stray values or raw markup");

/* refs: every printed page number is the page the item is on */
const allRefs = [];
const badRefs = [];
for (const ed of EDITIONS) {
  const pages = perEdition[ed.key];
  const where = new Map();
  for (const pg of pages) for (const id of [...pg.feature.split(/\s+/).filter(Boolean), ...pg.rundown]) if (!where.has(id)) where.set(id, pg.pageNo);
  for (const pg of pages) for (const ref of pg.refs) {
    allRefs.push(ref);
    const actual = where.get(ref.id) ?? null;
    if (actual === null) badRefs.push(`${ed.key}: ${ref.id} is not printed anywhere`);
    else if (String(parseInt(ref.printed, 10)) !== String(actual)) badRefs.push(`${ed.key}: ${ref.id} says "${ref.printed}" but prints on ${actual}`);
  }
}
add("refs", allRefs.length > 0 && !badRefs.length, badRefs.slice(0, 3).join(" | ") || `${allRefs.length} page numbers agree`);

/* whole: every article printed in full prints all its blocks once, in order */
const wholeBad = [];
for (const ed of EDITIONS) {
  const pages = perEdition[ed.key];
  for (const f of ed.features) {
    const it = ed.items[f.id];
    if (!it || !it.body || !it.body.length) continue;
    if (f.mode !== "full") continue;
    const id = it.id || f.id;
    const got = pages.flatMap((pg) => pg.blocks).filter((b) => b.startsWith(id + ":"));
    const want = Array.from({ length: it.body.length }, (_, i) => `${id}:${i}`);
    // a quote may wait for the next column while the text runs on (page kit §7.4), so the
    // quotes are checked for presence and everything else for order
    const text = (list) => list.filter((b) => !it.body[Number(b.split(":")[1])].quote);
    const same = JSON.stringify([...got].sort()) === JSON.stringify([...want].sort());
    if (!same || JSON.stringify(text(got)) !== JSON.stringify(text(want))) wholeBad.push(`${ed.key}: ${id} printed ${got.length} of ${want.length} blocks, or out of order`);
  }
}
add("whole", !wholeBad.length, wholeBad.slice(0, 3).join(" | ") || "every full article prints every block, in order");

/* reasons: every margin note explains the item it names, and only that item's reasons */
const badNotes = [];
for (const ed of EDITIONS) {
  const pages = perEdition[ed.key];
  const notes = pages.flatMap((pg) => pg.notes.map((n) => ({ ...n, page: pg.pageNo })));
  for (const note of notes) {
    const says = sentences(ed, note.id);
    const hits = says ? says.filter((x) => note.text.includes(x)).length : -1;
    if (hits !== 1) badNotes.push(`${ed.key} p${note.page}: ${note.id} ${says ? `says "${note.text.slice(0, 42)}" (${hits} own)` : "is not a feature"}`);
  }
  for (const f of ed.features) {
    const [want, got] = [sentences(ed, f.id).length, notes.filter((n) => n.id === f.id).length];
    if (want !== got) badNotes.push(`${ed.key}: ${f.id} has ${got} notes for ${want} reasons`);
  }
}
add("reasons", !badNotes.length, badNotes.slice(0, 3).join(" | ") || "every note prints one item's own reasons");

/* orphan: a heading may not be the last text block in its column */
const orphans = [];
for (const pg of all) {
  if (pg.role) continue;
  for (const h of pg.headings) {
    const below = pg.boxes.some((b) => {
      const near = b.y >= h.y + h.h - 2 && b.y <= h.y + h.h + 120;
      return near && Math.min(b.x + b.w, h.x + h.w) - Math.max(b.x, h.x) > Math.min(h.w, b.w) * 0.5;
    });
    if (!below) orphans.push(`p${pg.pageNo} "${h.t}"`);
  }
}
add("orphan", !orphans.length, orphans.slice(0, 3).join(" | ") || "no heading ends a column");

/* air: only the cover and the lead opener may breathe, and never with a void at the foot */
const badAir = [];
for (const ed of EDITIONS) {
  const airPages = perEdition[ed.key].filter((pg) => pg.air);
  if (airPages.length > 2) badAir.push(`${ed.key} has ${airPages.length} air pages`);
  for (const pg of airPages) {
    const hole = largestHole(pg, null);
    const atFoot = hole.y + hole.h >= pg.bodyBottom - GRID && hole.w >= pg.frame.w - GRID && hole.h > 160;
    if (atFoot) badAir.push(`${ed.key} p${pg.pageNo} void ${hole.w}x${hole.h} at the foot`);
  }
}
add("air", !badAir.length, badAir.slice(0, 3).join(" | ") || "air is on the cover and the lead opener only");

/* edge: a list row's right-most text ends at the row's rule, not past it */
const rowsAll = all.flatMap((pg) => pg.rows.map((r) => ({ ...r, page: pg.pageNo })));
const overRows = rowsAll.filter((r) => r.textRight > r.right + 1);
const worstRow = rowsAll.reduce((m, r) => Math.max(m, r.textRight - r.right), -999);
add("edge", rowsAll.length > 0 && !overRows.length, `${rowsAll.length} rows, worst ${Math.round(worstRow)}px past the rule`);

const dupes = junkText.match(/([A-Z][^,.;:()\n]{2,40}), \1/g);
add("dup", !dupes, dupes ? `repeats: ${[...new Set(dupes)].slice(0, 3).join(" | ")}` : "no repeated name");

/* rule: no text box may sit on a horizontal rule */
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

/* numbers: the three counted facts, computed from the fixture, never from the page */
const factBad = [];
for (const ed of EDITIONS) {
  const facts = {};
  for (const pg of perEdition[ed.key]) for (const n of pg.facts) facts[n.k] = n.t;
  const want = numbersOf(ed);
  for (const k of ["longest", "shortest", "all"]) {
    if (!facts[k] || !facts[k].includes(want[k])) factBad.push(`${ed.key} ${k}: "${facts[k] || "missing"}" should hold "${want[k]}"`);
  }
}
add("numbers", !factBad.length, factBad.slice(0, 3).join(" | ") || "longest, shortest and the pool counts agree");

/* touch: two text boxes on one line closer than 8 px without overlapping */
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

/* leadrepeat: the cover prints the lead once, as the lead */
const leadBad = [];
for (const ed of EDITIONS) {
  const cover = perEdition[ed.key].find((pg) => pg.role === "cover");
  if (!cover) leadBad.push(`${ed.key}: no page is marked data-role="cover"`);
  else if (!cover.lead) leadBad.push(`${ed.key}: the cover does not mark data-lead`);
  else if (cover.refs.some((r) => r.id === cover.lead)) leadBad.push(`${ed.key}: the cover lists the lead ${cover.lead} in its feature list`);
}
add("leadrepeat", !leadBad.length, leadBad.slice(0, 3).join(" | ") || "the lead is printed once");

/* once: features, pairing lines and rundown lines cover every item, and the counts agree */
const onceBad = [];
for (const ed of EDITIONS) {
  const pages = perEdition[ed.key];
  const ids = allIds(ed);
  const feats = new Set(pages.flatMap((pg) => pg.feature.split(/\s+/).filter(Boolean)));
  const pairs = new Set(pages.flatMap((pg) => pg.pairing));
  const run = new Set(pages.flatMap((pg) => pg.rundown));
  const union = new Set([...feats, ...pairs, ...run]);
  const twice = ids.filter((id) => [feats, pairs, run].filter((g) => g.has(id)).length > 1);
  const missing = ids.filter((id) => !union.has(id));
  if (union.size !== ids.length || twice.length || missing.length) {
    onceBad.push(`${ed.key}: ${union.size} of ${ids.length}, twice ${twice.join(",") || "-"}, missing ${missing.join(",") || "-"}`);
  }
  const counts = [...new Set(pages.flatMap((pg) => pg.counts))];
  for (const c of counts) {
    const n = parseInt(String(c).match(/\d+/)?.[0] ?? "NaN", 10);
    if (n !== run.size) onceBad.push(`${ed.key}: prints "${c}" but has ${run.size} rundown lines`);
  }
  if (!counts.length) onceBad.push(`${ed.key}: no [data-rundown-count] printed`);
}
add("once", !onceBad.length, onceBad.slice(0, 3).join(" | ") || `${allIds(EDITIONS[0]).length} items, each once, counts agree`);

/* colour: with the colour off, a page prints white, black or a grey */
const tinted = all.flatMap((pg) => pg.tinted.map((t) => `p${pg.pageNo} ${t}`));
add("colour", noneOption && !tinted.length, noneOption ? tinted.slice(0, 3).join(" | ") || "no colour on any page" : 'no [data-colour="none"] control');

/* picfill: a picture fills its cell, or says why it may not */
const narrow = all.flatMap((pg) => pg.narrowArt.map((a) => ({ ...a, page: pg.pageNo }))).filter((a) => a.w < a.cell * 0.95);
add("picfill", !narrow.length, narrow.slice(0, 3).map((a) => `p${a.page} ${Math.round(a.w)} of ${Math.round(a.cell)} ("${a.label}")`).join(" | ") || "every picture fills its cell");

/* ---------- the flow's own checks (a file with a fit record) ---------- */
if (model.flow) {
  const slackBad = [];
  const balanceBad = [];
  const scaleBad = [];
  const fitBad = [];
  for (const ed of EDITIONS) {
    const pages = perEdition[ed.key];
    const recs = reports[ed.key] || [];
    const last = pages[pages.length - 1];
    if (!recs.length) { fitBad.push(`${ed.key}: no window.FIT_REPORT entry`); continue; }
    for (const pg of pages) {
      const rec = recs.find((r) => String(r.page) === String(pg.pageNo));
      // slack: at most one sixth of the page, in one piece, on every page but the last
      const bottoms = new Map();
      for (const b of (pg.flowBoxes && pg.flowBoxes.length ? pg.flowBoxes : pg.contentBoxes)) {
        const c0 = Math.floor((b.x - pg.frame.x) / GRID), c1 = Math.ceil((b.x + b.w - pg.frame.x) / GRID);
        for (let c = c0; c < c1; c++) bottoms.set(c, Math.max(bottoms.get(c) ?? 0, b.y + b.h));
      }
      const bottomsAll = [...bottoms.values()];
      const used = bottomsAll.length ? Math.max(...bottomsAll) : pg.contentTop;
      const height = pg.contentBottom - pg.contentTop;
      const measSlack = pg.contentBottom - used;
      if (pg !== last && !pg.finding) {
        if (measSlack > height / 6 + 2) slackBad.push(`${ed.key} p${pg.pageNo}: ${Math.round(measSlack)} px of ${Math.round(height)} empty at the foot`);
      }
      // fit: the record agrees with the measurement
      if (!rec) fitBad.push(`${ed.key} p${pg.pageNo}: no fit entry`);
      else if (Math.abs(rec.slack - measSlack) > 2) fitBad.push(`${ed.key} p${pg.pageNo}: record says ${rec.slack} px, measured ${Math.round(measSlack)} px`);
      // balance: text columns within a line, cells within a line
      for (const s of pg.strips) {
        if (s.cols && s.cols.left && s.cols.right) {
          const d = Math.abs(s.cols.left - s.cols.right);
          if (d > LINE + 2) balanceBad.push(`${ed.key} p${pg.pageNo} text: columns differ by ${Math.round(d)} px`);
        }
        if (s.cells && s.cells.length > 1) {
          const d = Math.max(...s.cells) - Math.min(...s.cells);
          if (d > LINE + 2) balanceBad.push(`${ed.key} p${pg.pageNo} cells: cells differ by ${Math.round(d)} px`);
        }
      }
      // scale: every vertical gap is 6, 12, 24 or 48, or the recorded foot slack
      const boxes = pg.role === "cover" || pg.air ? [] : pg.blocks;
      for (const b of boxes) {
        let best = null;
        for (const a of boxes) {
          if (a === b) continue;
          const ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
          if (ox < Math.min(a.w, b.w) * 0.5) continue;
          const bottom = a.y + a.h;
          if (bottom > b.y + 1) continue;
          if (!best || bottom > best.y + best.h) best = a;
        }
        if (!best) continue;
        if (!isFinite(b.y) || !isFinite(best.y) || !isFinite(best.h)) continue;
        let gap = b.y - (best.y + best.h);
        for (const r of pg.rules) {
          if (r.y >= best.y + best.h - 1 && r.y + r.h <= b.y + 1 && Math.min(r.x + r.w, b.x + b.w) - Math.max(r.x, b.x) > 0) gap -= r.h;
        }
        if (gap < 0.5) continue;
        if (SCALE.some((v) => Math.abs(gap - v) <= 1)) continue;
        if (Math.abs(gap - (rec ? rec.slack : 0)) <= 2) continue;
        scaleBad.push(`${ed.key} p${pg.pageNo}: ${Math.round(gap)} px between "${best.t}" and "${b.t}"`);
      }
    }
  }
  add("slack", !slackBad.length, slackBad.slice(0, 3).join(" | ") || "no page but the last is more than one sixth empty");
  add("balance", !balanceBad.length, balanceBad.slice(0, 3).join(" | ") || "text columns and cells are within one line");
  add("scale", !scaleBad.length, scaleBad.slice(0, 5).join(" | ") || "every vertical gap is 6, 12, 24 or 48 px");
  add("fit", !fitBad.length, fitBad.slice(0, 3).join(" | ") || "the fit record has an entry per page and agrees");

  // special: the procedure names nothing from the material
  const dir = dirname(FILE);
  let src = "";
  try { src = readFileSync(join(dir, "flow.js"), "utf8"); } catch (e) { src = ""; }
  const names = new Set();
  for (const ed of EDITIONS) {
    for (const id of allIds(ed)) names.add(id);
    for (const id of allIds(ed)) names.add(itemOf(ed, id).creator);
    names.add(ed.label);
  }
  const markupFree = src.replace(/<[^>]*>/g, " ");
  const hits = [...names].filter((n) => n && new RegExp(`(^|[^A-Za-z0-9_-])${n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^A-Za-z0-9_-]|$)`).test(markupFree));
  add("special", src.length > 0 && !hits.length, hits.length ? `flow.js names ${hits.slice(0, 6).join(", ")}` : "flow.js names no item, creator or edition");

  const findings = all.filter((pg) => pg.finding);
  if (findings.length) {
    console.log("findings (pages that show a rule's limit, not a pass):");
    for (const f of findings) console.log(`  p${f.pageNo}: ${f.finding}`);
  }
}

await browser.close();

const pad = (s, n) => String(s).padEnd(n);
console.log(`\n${FILE}\n` + pad("check", 26) + pad("result", 8) + "detail");
for (const r of rows) console.log(pad(r.id, 26) + pad(r.ok ? "ok" : "FAIL", 8) + r.detail);
const failed = rows.filter((r) => !r.ok);
const counts = EDITIONS.map((ed) => `${perEdition[ed.key].length} ${ed.key}`).join(" + ");
console.log(`\n${failed.length} failure${failed.length === 1 ? "" : "s"} over ${counts} pages`);
process.exit(failed.length ? 1 : 0);
