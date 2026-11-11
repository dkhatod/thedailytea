// Read the drawn page, not the plan: what the reader would actually meet.
// node scripts/slice/probe-dom.mjs <url> <width> <out.json> [mobile]
//
// The drawn document, as data. Every drawn source block carries data-block /
// data-kind / data-occurrence (scripts/slice/surface/slice.js), so the emission ledger
// can be reconciled against what the browser actually has, not against the plan.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "<url> [width=1440] [out=/tmp/dom.json] [mobile=0] [--help]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/probe-dom.mjs", USAGE);

import fs from "node:fs";
import { createHash } from "node:crypto";

const CDP = process.env.CHROME_PORT || "9341"; // Chrome DevTools port; set CHROME_PORT to move it
const [, , url, w = "1440", out = "/tmp/dom.json", mobile = "0"] = process.argv;
const sha = (text) => createHash("sha256").update(text).digest("hex");
const origin = new URL(url).origin;
const planDir = new URL(url).searchParams.get("plans") ?? ".";
const width = Number(w);
const shape = width < 760 ? "phone" : "a4";
const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${CDP}/json/version`)).json();
const target = await (await fetch(`http://127.0.0.1:${CDP}/json/new?about:blank`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
await new Promise((r) => ws.addEventListener("open", r));
const send = (method, params = {}) => new Promise((r) => { const c = ++id; pending.set(c, r); ws.send(JSON.stringify({ id: c, method, params })); });
await send("Page.enable"); await send("Runtime.enable");
// Draw the surface this snapshot will be bound to. A cached script is a different renderer
// from the one the hash names, so the snapshot would claim evidence it never had.
await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Emulation.setDeviceMetricsOverride", { width: Number(w), height: 900, deviceScaleFactor: 2, mobile: mobile === "1" });
await send("Page.navigate", { url });
await new Promise((r) => setTimeout(r, 2500));
// Force lazy pictures to load: a picture below the fold has no intrinsic size yet, and
// "0x0" would be read as a broken image rather than an unloaded one.
await send("Runtime.evaluate", { expression: `(async () => {
  const step = innerHeight;
  for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
    window.scrollTo(0, y);
    await new Promise((r) => setTimeout(r, 120));
  }
  window.scrollTo(0, 0);
  await Promise.all([...document.querySelectorAll('img')].map((img) =>
    img.complete ? Promise.resolve() : new Promise((r) => { img.onload = img.onerror = r; })));
})()` , awaitPromise: true });
await new Promise((r) => setTimeout(r, 1200));

// Bind the snapshot to what it is a snapshot of. A snapshot without these hashes is not
// evidence: the reconciler reports "not checked" rather than zero findings.
const planText = await (await fetch(`${origin}${planDir}/plan-${shape}.json`, { cache: "no-store" })).text();
// `stance.css` is part of the renderer: it decides every size, leading and colour the page
// computes, so a snapshot drawn with a different stance sheet is a different page.
const surfaceNames = ["index.html", "stance.css", "slice.css", "slice.js"];
const surfaceDigest = createHash("sha256");
for (const name of surfaceNames) {
  const text = await (await fetch(`${origin}/scripts/slice/surface/${name}`, { cache: "no-store" })).text();
  surfaceDigest.update(name).update("\0").update(text);
}
const probe = await send("Runtime.evaluate", {
  returnByValue: true,
  expression: `JSON.stringify({
    innerWidth, scrollWidth: document.documentElement.scrollWidth,
    pages: [...document.querySelectorAll('.page')].map((page) => {
      // The measure is the body column's characters per line, sampled from the longest
      // paragraphs on the page. Reading it from one short line (a label, a last line) reports
      // 3ch on a page of text, which is a measurement artefact, not a defect of the page.
      const bodyParas = [...page.querySelectorAll('.body > p')]
        .filter((p) => (p.textContent ?? '').trim().length >= 120)
        .sort((a, b) => (b.textContent ?? '').length - (a.textContent ?? '').length)
        .slice(0, 3);
      let sampledChars = 0;
      let sampledLines = 0;
      let bodyTextPx = null;
      for (const para of bodyParas) {
        const range = document.createRange();
        range.selectNodeContents(para);
        const tops = new Set();
        for (const rect of range.getClientRects()) {
          if (rect.width > 2 && rect.height > 2) tops.add(Math.round(rect.top));
        }
        sampledChars += (para.textContent ?? '').length;
        sampledLines += tops.size;
        const box = para.getBoundingClientRect();
        bodyTextPx = Math.round(box.width);
      }
      const measure = {
        body_text_px: bodyTextPx,
        sampled_chars: sampledChars,
        sampled_lines: sampledLines,
        chars_per_line: sampledLines ? Math.round(sampledChars / sampledLines) : null,
        font_px: bodyParas.length ? parseFloat(getComputedStyle(bodyParas[0]).fontSize) : null,
      };
      const text = (el) => el ? el.textContent.trim() : null;
      const ps = [...page.querySelectorAll('.body p')].map((p) => p.textContent.trim());
      const pageRect = page.getBoundingClientRect();
      return {
        id: page.id, role: page.dataset.role,
        height: Math.round(pageRect.height * 10) / 10,
        width: Math.round(pageRect.width * 10) / 10,
        // The page element's own scroll height: an independent second reading of how much
        // the page holds, which catches a clipped overflow the bounding box would hide.
        scroll_height: page.scrollHeight,
        section: text(page.querySelector('.page-head .section')),
        kicker: text(page.querySelector('.kicker')),
        head: text(page.querySelector('h2.head')),
        deck: text(page.querySelector('.deck')),
        byline: text(page.querySelector('.byline')),
        pull: text(page.querySelector('blockquote.pull')),
        stat: page.querySelector('.stat') ? { value: text(page.querySelector('.stat .value')), clause: text(page.querySelector('.stat .clause')) } : null,
        // The outgoing cue: what tells the reader the story continues and where. The incoming
        // cue is a separate element, so a page's two cues cannot be read as one.
        jump: text(page.querySelector('.jump.out')),
        jump_in: text(page.querySelector('.jump.in')),
        note: text(page.querySelector('.note')),
        held: [...page.querySelectorAll('.held-list li')].map((li) => li.textContent.trim()),
        folio: text(page.querySelector('.folio')),
        // Where each cue is drawn, and what it sits inside. A text-only reading proves the cue
        // printed, not that it printed at the end of the page it belongs to: "continued from 5"
        // in the foot reads as if it were the cue pointing away. The check reads these boxes
        // (report.cue_findings), not the string.
        cues: (() => {
          const box = (node) => {
            const rect = node?.getBoundingClientRect();
            return rect ? { top: Math.round(rect.top * 10) / 10, bottom: Math.round(rect.bottom * 10) / 10 } : null;
          };
          const headRegion = page.querySelector('.page-head');
          const folioRegion = page.querySelector('.folio');
          const cue = (selector, homes) => {
            const node = page.querySelector(selector);
            if (!node) return null;
            const [where] = Object.entries(homes).find(([, region]) => region?.contains(node)) ?? [];
            return {
              text: node.textContent.trim(),
              inside: where ?? 'other',
              box: box(node),
              // The block the cue says continues there. A page can finish one story and carry
              // another that goes on, so the out-cue's destination is resolved from a block, and
              // this is that block as the drawing states it.
              block: node.dataset.jumpBlock === undefined ? null : Number(node.dataset.jumpBlock),
            };
          };
          return {
            in: cue('.jump.in', { head: headRegion, column: page.querySelector('.sheet') }),
            out: cue('.jump.out', { folio: folioRegion }),
            head: box(headRegion),
            folio_box: box(folioRegion),
            first_block: box(page.querySelector('.sheet [data-block]')),
            last_block: box([...page.querySelectorAll('.sheet [data-block]')].pop()),
            // The running head is one line of a fixed box; the title is the part that gives way.
            // These widths say how much of it the reader gets, so "the title is readable" is a
            // number and not a guess.
            head_fit: (() => {
              const headNode = headRegion;
              const running = page.querySelector('.running');
              if (!headNode || !running) return null;
              const width = (node) => (node ? Math.round(node.getBoundingClientRect().width * 10) / 10 : null);
              const number = (value) => (value === undefined || value === '' ? null : Number(value));
              return {
                head_w: Math.round(headNode.clientWidth * 10) / 10,
                head_h: Math.round(headNode.getBoundingClientRect().height * 10) / 10,
                head_scroll_w: headNode.scrollWidth,
                running_w: Math.round(running.clientWidth * 10) / 10,
                running_scroll_w: running.scrollWidth,
                running_text: running.textContent.trim(),
                section_w: width(headNode.querySelector('.section')),
                role_w: width(headNode.querySelector('.role')),
                // The widths that chose where the cue prints, as the renderer measured them: the
                // room the head's line had for words, the title's natural width, the cue's. A
                // choice nobody can re-check is a guess with a comment.
                cue_home: headNode.dataset.cueHome ?? null,
                cue_room: number(headNode.dataset.cueRoom),
                title_w: number(headNode.dataset.titleW),
                cue_w: number(headNode.dataset.cueW),
              };
            })(),
          };
        })(),
        paragraphs: ps.length,
        first: ps[0] ? ps[0].slice(0, 70) : null,
        last: ps.length ? ps[ps.length - 1].slice(0, 70) : null,
        pictures: [...page.querySelectorAll('img')].map((img) => ({
          w: img.naturalWidth,
          h: img.naturalHeight,
          ok: img.naturalWidth > 0,
          // The full source, not a suffix: identity is host + path, and a truncated URL cannot
          // be matched to the source block it came from.
          src: img.currentSrc || img.src,
          alt: img.alt ?? '',
        })),
        blocks: [...page.querySelectorAll('[data-block]')].map((node) => {
          const rect = node.getBoundingClientRect();
          const lists = [...node.querySelectorAll('li')].map((li) => li.textContent.trim());
          const lineHeight = parseFloat(getComputedStyle(node).lineHeight) || 0;
          return {
            block: Number(node.dataset.block),
            kind: node.dataset.kind,
            // A paragraph the plan continues prints in two pieces. The piece index, the number of
            // lines the piece actually drew, and the indent it opened with are read here, so the
            // check can assert "at least two lines each side" and "no indent on the second half"
            // against the page instead of against the plan that asked for it.
            part: node.dataset.part === undefined ? null : Number(node.dataset.part),
            // How many pieces this block was cut into, and the line the first piece ends on, as
            // the plan declared them (data-parts, data-split-after). The height of a continued
            // paragraph depends on where it was cut, so a page that drew another cut is another
            // page: without these two the match could only compare block indices, and a page that
            // split the paragraph elsewhere holds the same indices.
            parts: node.dataset.parts === undefined ? null : Number(node.dataset.parts),
            split_after:
              node.dataset.splitAfter === undefined ? null : Number(node.dataset.splitAfter),
            // Where the renderer cut the source, in **UTF-16 code units**: the unit of a
            // JavaScript string index, which is what matchAll and slice count. The unit is in
            // the name because the ledger converts it once to characters; a bare number read as a
            // character index refused every faithful split that contained an emoji.
            split_offset_utf16:
              node.dataset.splitOffsetUtf16 === undefined
                ? null
                : Number(node.dataset.splitOffsetUtf16),
            lines: lineHeight ? Math.round(rect.height / lineHeight) : null,
            indent_px: Math.round((parseFloat(getComputedStyle(node).textIndent) || 0) * 10) / 10,
            starts_paragraph: node.classList.contains('start'),
            source_kind: node.dataset.sourceKind ?? null,
            occurrence: node.dataset.occurrence === undefined ? null : Number(node.dataset.occurrence),
            src: node.dataset.kind === 'image' ? node.currentSrc || node.src : null,
            items: lists.length ? lists : null,
            // A piece of a continued paragraph is compared with its slice of the source, so its
            // own edges are evidence: trimming one would hide the whitespace or the NBSP the
            // check exists to prove survived. Every other row is trimmed as before.
            text: ['image', 'list'].includes(node.dataset.kind)
              ? null
              : (node.dataset.part === undefined ? node.textContent.trim() : node.textContent),
            // presence with a size: a separate, weaker claim than "the reader can read it"
            visible: rect.width > 0 && rect.height > 0 && node.getClientRects().length > 0,
            height: Math.round(rect.height * 10) / 10,
            // What the block costs the page: its box plus the margins that separate it from
            // its neighbours. The style sheet decides those, so the page must not guess them
            // with a constant; the box alone undercounts a heading by 35px.
            cost: Math.round((
              rect.height
              + (parseFloat(getComputedStyle(node).marginTop) || 0)
              + (parseFloat(getComputedStyle(node).marginBottom) || 0)
            ) * 10) / 10,
            // The drawn box of a picture, compared with the box the plan declared.
            width: Math.round(rect.width * 10) / 10,
            // A picture that did not fit where the plan put it, and prints on this page instead.
            deferred_from: node.dataset.deferredFrom === undefined ? null : Number(node.dataset.deferredFrom),
          };
        }),
        repeats: [...page.querySelectorAll('[data-repeat]')].map((node) => ({
          device: node.dataset.repeat,
          text: (node.dataset.repeat === 'figure'
            ? (node.querySelector('[data-repeat-value]')?.textContent ?? '') + ' ' +
              (node.querySelector('[data-repeat-clause]')?.textContent ?? '')
            : node.querySelector('[data-repeat-text]')?.textContent ?? ''
          ).trim(),
          value: node.querySelector('[data-repeat-value]')?.textContent?.trim() ?? null,
          clause: node.querySelector('[data-repeat-clause]')?.textContent?.trim() ?? null,
          label: node.querySelector('[data-repeat-label]')?.textContent?.trim() ?? '',
        })),
        // What each display repeat costs this page: its box, its margins, and the grid row
        // gap it opens. Not the page height it adds — the page has a min-height, so removing
        // a repeat from a page that is already over its box reports only the overage.
        repeat_cost: (() => {
          const cost = {};
          const nodes = [
            ['pull_quote', page.querySelector('blockquote.pull')],
            ['figure', page.querySelector('.region.stat')],
          ];
          for (const [name, node] of nodes) {
            if (!node) continue;
            const cs = getComputedStyle(node);
            const parent = node.parentElement;
            const gap = parent ? parseFloat(getComputedStyle(parent).rowGap) || 0 : 0;
            cost[name] = Math.round((
              node.getBoundingClientRect().height
              + (parseFloat(cs.marginTop) || 0)
              + (parseFloat(cs.marginBottom) || 0)
              + gap
            ) * 10) / 10;
          }
          return cost;
        })(),
        // The text-dependent furniture: what the page prints above and below its blocks. The
        // page head and the folio are fixed chrome and live in the page box; the kicker, the
        // head, the deck, the byline and the jump are the source's own words, so their height
        // is a measurement, not a constant.
        chrome_px: (() => {
          // Every furniture element the page prints, not the first of each kind: a page that
          // prints both cues is two lines taller than one that prints one, and a reserve
          // compared against only the first cue under-measures the page by exactly that line.
          const cost = (node) => {
            const cs = getComputedStyle(node);
            return node.getBoundingClientRect().height
              + (parseFloat(cs.marginTop) || 0) + (parseFloat(cs.marginBottom) || 0);
          };
          // Scoped to .sheet: the text-dependent furniture is what prints on top of the body
          // box. A cue drawn in the running head or the folio lives in header_h / folio_h,
          // which the page box already carries, so counting it here would reserve for it twice.
          return Math.round([...page.querySelectorAll('.sheet .kicker, .sheet h2.head, .sheet .deck, .sheet .byline, .sheet .jump')]
            .reduce((sum, node) => sum + cost(node), 0) * 10) / 10;
        })(),
        bodyFontPx: page.querySelector('.body p') ? parseFloat(getComputedStyle(page.querySelector('.body p')).fontSize) : null,
        measure,
        plate_height_px: (() => {
          const plate = page.querySelector('.plate img');
          const box = plate?.getBoundingClientRect();
          return box ? Math.round(box.height * 10) / 10 : null;
        })(),
      };
    }),
  })`,
});
const report = JSON.parse(probe.result.result.value);
// The page box the plan states, recorded on every page: the snapshot then says what it was
// measured against, and the manifest can name both numbers when a page does not fit.
const planDoc = JSON.parse(planText);
const boxPx = planDoc?.geometry?.page_h ?? null;
for (const page of report.pages) page.box_height_px = boxPx;
report.plan_sha256 = sha(planText);
report.surface_sha256 = surfaceDigest.digest("hex");
report.plan_path = `${planDir}/plan-${shape}.json`;
report.visibility = {
  blocks: report.pages.reduce((n, page) => n + (page.blocks?.length ?? 0), 0),
  zero_size: report.pages.reduce((n, page) => n + (page.blocks ?? []).filter((row) => !row.visible).length, 0),
  note: "presence with a non-zero box; clipping and perceived reading order are not measured",
};
fs.writeFileSync(out, JSON.stringify(report, null, 2) + "\n");
console.log(JSON.stringify({ ok: true, out, pages: report.pages.length, width: report.innerWidth, scrollWidth: report.scrollWidth, shape, visibility: report.visibility }));
await fetch(`http://127.0.0.1:${CDP}/json/close/${target.id}`); ws.close(); process.exit(0);
