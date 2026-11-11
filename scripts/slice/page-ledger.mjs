// The empty-space ledger: what each page got, what it drew, and why it stopped.
//
// node scripts/slice/page-ledger.mjs [--target mixed-day:a4] [--target long-read:a4]
//                                   [--out docs/studies/empty-space-ledger.json]
//                                   [--pages A1,A4,A6]
//
// The reviewer's question (harness-local/agent-workflow/handoffs/2026-11-11-reader-curation-
// diagnosis.md §3) is not "is the page full". It is *why is it not*, and the answer is one of
// three: the geometry or the accounting is wrong, the composer had eligible material and room it
// did not take, or a rule in force says the page ends here. This script measures both halves of
// the argument — the plan's own accounting and the drawing the browser actually made — and names
// the class with the numbers that decided it. It composes nothing and changes no renderer.
//
// Two units appear below and they are not interchangeable:
//   * **layout px** — CSS px before the sheet's camera scale. `clientHeight`, `scrollHeight` and
//     the plan's `geometry` are all in this unit, so an allocation and a need are compared in it.
//   * **rendered px** — what `getBoundingClientRect()` returns on a scaled sheet; the reader draws
//     an A4 sheet at 0.818 on a 1440 viewport. Rects are divided by the measured scale, so every
//     number in the JSON is layout px unless it is under a `rendered` key.
import { askedForHelp, sayHelp } from "./usage.mjs";

const USAGE = "[--target NAME:SHAPE] [--out PATH] [--pages A1,A4]";
// A flag that means "tell me what you do" must never do the thing (TASK-DK0352).
if (askedForHelp()) sayHelp("node scripts/slice/page-ledger.mjs", USAGE);

import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { execSync } from "node:child_process";
import { evaluateOnPage, VIEWPORT } from "./cdp.mjs";

const ROUTE = "http://127.0.0.1:5199/workbench/plan";

/** Where each snapshot's material is read from. The plan names the digest; this is the file. */
const MATERIAL = {
  "mixed-day": "scripts/slice/fixtures/mixed-day.json",
  "long-read": "harness-local/freeze/long-read/material.json",
};

/** More than this, and the allocation and the drawing disagree about the same placement. */
const OVER_BY = 0.1;
/** A page the plan calls full, drawn with more than this share of its body empty, is a defect. */
const SLACK_BY = 0.1;
/** At or below this share of the body room free, the plan is calling the page full. */
const CALLED_FULL_BELOW = 0.1;

const args = process.argv.slice(2);
const argv = (name, fallback) => {
  const at = args.indexOf(`--${name}`);
  return at === -1 ? fallback : args[at + 1];
};
const targets = args.flatMap((arg, at) => (arg === "--target" ? [args[at + 1]] : []));
if (targets.length === 0) targets.push("mixed-day:a4", "long-read:a4");
const outPath = path.resolve(argv("out", "docs/studies/empty-space-ledger.json"));
const wantPages = argv("pages", null) ? new Set(argv("pages", null).split(",")) : null;

const round = (value, places = 1) =>
  !Number.isFinite(value) ? null : Math.round(value * 10 ** places) / 10 ** places;

// ---------------------------------------------------------------------------------------------
// The material. `mixed-day` calls its blocks `blocks`; the frozen long-read calls them `body`.
// ---------------------------------------------------------------------------------------------
function sourceBlocks(material) {
  return (material.items ?? []).map((item, index) => ({
    item: item.id ?? `item-${String(index).padStart(2, "0")}`,
    title: (item.title ?? "").trim(),
    blocks: (item.blocks ?? item.body ?? []).length,
  }));
}

// ---------------------------------------------------------------------------------------------
// The plan: what the composer says each page holds, and what it says came next.
// ---------------------------------------------------------------------------------------------
function planRows(plan) {
  const rows = (plan.pages ?? []).map((page, index) => {
    const label = `A${index + 1}`;
    // Every (item, block) the plan prints, in the edition's reading order: page order, then
    // region order, then the region's body order. "The next material" is a page's successor here.
    const printed = [];
    for (const region of page.regions ?? []) {
      const owner = region.item ?? page.item;
      const blocks = (region.blocks?.body ?? [])
        .map((entry) => entry.block)
        .filter((block) => typeof block === "number");
      for (const block of blocks) printed.push({ page: page.number, label, item: owner, block, role: region.role });
    }
    return { label, index, page, printed };
  });
  // The price the composer itself recorded for the next story's opening in this box: the pages
  // that broke on capacity state the opening's need beside the room it had.
  const capacity = rows.find((row) => row.page.reason?.code === "break.capacity");
  const openingPrice = capacity?.page.reason?.params?.needed_px ?? null;
  return { rows, openingPrice, openingFrom: capacity ? capacity.label : null };
}

// ---------------------------------------------------------------------------------------------
// The drawing, read through CDP. Every sheet is measured twice: as the reader left it — distant
// pages carry `content-visibility: auto`, which skips layout — and with that skip lifted, which is
// what `@media print` does because a printed page's contents must not depend on where the viewport
// was (PlacedSheet.svelte). The two passes are compared, and a page whose numbers move is reported
// as such rather than being quietly mixed with the rest.
// ---------------------------------------------------------------------------------------------
const MEASURE = (pageWidth) => `(async () => {
  const PAGE_W = ${pageWidth};
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  await document.fonts.ready;
  const px = (value) => Math.round(value * 10) / 10;

  // Ink: the union of every text run and every picture under a node. A range's client rects are
  // where the glyphs are, so this is the drawing and not the box the drawing was given.
  const inkOf = (root) => {
    let top = Infinity, bottom = -Infinity, left = Infinity, right = -Infinity, rects = 0;
    const add = (rect) => {
      if (!rect || rect.width <= 0.5 || rect.height <= 0.5) return;
      rects += 1;
      top = Math.min(top, rect.top); bottom = Math.max(bottom, rect.bottom);
      left = Math.min(left, rect.left); right = Math.max(right, rect.right);
    };
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const rect of range.getClientRects()) add(rect);
    }
    for (const img of root.querySelectorAll('img')) add(img.getBoundingClientRect());
    return rects === 0 ? null : { top, bottom, left, right, rects };
  };

  const measure = () => {
    const sheets = [...document.querySelectorAll('.placed-sheet')];
    const first = sheets[0];
    if (!first) return null;
    const scale = PAGE_W > 0 ? first.getBoundingClientRect().width / PAGE_W : 1;
    const toLayout = (value) => value / scale;

    return {
      scale: Math.round(scale * 1000) / 1000,
      pages: sheets.map((sheet) => {
        const sheetRect = sheet.getBoundingClientRect();
        const grid = sheet.querySelector('.grid');
        const gridRect = grid.getBoundingClientRect();
        const gridStyle = getComputedStyle(grid);
        const rows = (gridStyle.gridTemplateRows || '').split(' ').filter((row) => row !== 'none');
        const children = [...grid.children].map((node) => {
          const rect = node.getBoundingClientRect();
          const ink = inkOf(node);
          return {
            tag: node.tagName,
            cls: node.className.toString().replace(/\\bsvelte-[\\w-]+\\b/g, '').trim(),
            item: node.dataset.item ?? null,
            role: node.dataset.role ?? null,
            gridRow: getComputedStyle(node).gridRow,
            gridColumn: getComputedStyle(node).gridColumn,
            alloc: px(toLayout(rect.height)),
            bodyTop: px(toLayout(rect.top - gridRect.top)),
            client: node.clientHeight,
            scroll: node.scrollHeight,
            // The ink's bottom edge, relative to the placement's own top (the allocation's
            // partner), and in the body box's coordinates (so a page's ink union can be taken
            // without counting the page furniture, which lives outside the grid).
            inkBottom: ink ? px(toLayout(ink.bottom - rect.top)) : null,
            bodyInkBottom: ink ? px(toLayout(ink.bottom - gridRect.top)) : null,
            text: (node.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 70) || null,
          };
        });
        const chrome = inkOf(sheet);
        return {
          key: sheet.dataset.page ?? null,
          ready: sheet.classList.contains('is-ready'),
          off: sheet.classList.contains('is-off'),
          abs: { left: sheetRect.left + scrollX, top: sheetRect.top + scrollY },
          rendered: { width: px(sheetRect.width), height: px(sheetRect.height) },
          layout: { width: px(toLayout(sheetRect.width)), height: px(toLayout(sheetRect.height)) },
          // The whole sheet's ink includes the running head and the foot rule, which live in the
          // page's margins. Kept for "what the page occupies"; the body ink is taken from the grid.
          sheetInk: chrome ? { top: px(toLayout(chrome.top - sheetRect.top)), bottom: px(toLayout(chrome.bottom - sheetRect.top)) } : null,
          grid: {
            clientHeight: grid.clientHeight,
            scrollHeight: grid.scrollHeight,
            padTop: parseFloat(gridStyle.paddingTop) || 0,
            padBottom: parseFloat(gridStyle.paddingBottom) || 0,
            rows: rows.length,
            rowPx: rows.length ? px(parseFloat(rows[0])) : null,
            gutter: parseFloat(gridStyle.rowGap) || 0,
            columns: (gridStyle.gridTemplateColumns || '').split(' ').filter((c) => c !== 'none').length,
          },
          children,
        };
      }),
    };
  };

  const before = measure();
  // The second reading lifts the skip optimisation only. The sheet's box is set inline from the
  // composed page, so it keeps its printed size; what changes is that every descendant is laid out
  // and can be measured. This is the page a reader meets when they turn to it (is-ready) and the
  // page print renders (@media print both set content-visibility: visible).
  const woke = document.createElement('style');
  woke.textContent = '.placed-sheet, .placed-sheet * { content-visibility: visible !important; }';
  document.head.append(woke);
  await wait(200);
  const after = measure();
  return JSON.stringify({ before, after });
})()`;

/** The page, drawn and woken, or a named refusal. */
async function draw(url, pageWidth) {
  const readings = await evaluateOnPage(url, MEASURE(pageWidth));
  if (readings === null) return null;
  const drawing = readings.after ?? readings.before;
  if (!drawing?.pages?.length) throw new Error(`the reader drew no sheet at ${url}`);
  return {
    before: readings.before,
    after: drawing,
    wokeChanged: JSON.stringify(readings.before) !== JSON.stringify(readings.after),
  };
}

// ---------------------------------------------------------------------------------------------
// The class. Four questions, asked in this order, each answered with numbers.
// ---------------------------------------------------------------------------------------------
function classify(page) {
  if (!page.measured) {
    return { cls: "unclassified", why: "the browser drew no sheet for this page" };
  }
  if (page.placements.length !== page.plan_regions) {
    // The index and the close are drawn from the edition's shape, not from a page of source
    // blocks: a plan region for them would be invented. Any other mismatch means the drawing
    // and the plan are describing different pages, and nothing here can be said about it.
    if (!(page.plan_regions === 0 && (page.role === "index" || page.role === "close" || page.role === "turn"))) {
      return {
        cls: "unclassified",
        why: `the drawing carries ${page.placements.length} placements and the plan states ${page.plan_regions}`,
      };
    }
  }
  // (a) the page's own geometry: the placements it was given do not fit the body it has.
  if (page.body_overflow_px !== null && page.drawn_body_box_px !== null && page.body_overflow_px > page.drawn_body_box_px * OVER_BY) {
    return {
      cls: "geometry-defect",
      sub: "body-overruns",
      why: `the placements' ink reaches ${page.body_ink_bottom_px} px of the ${page.drawn_body_box_px} px body box it drew, and ${page.body_overflow_px} px of it runs past the sheet`,
    };
  }
  // (a) the placement contract: content that runs past the box it was given is clipped or collides.
  if (page.overruns.length > 0) {
    const worst = page.overruns.reduce((a, b) => (b.over_share > a.over_share ? b : a));
    return {
      cls: "geometry-defect",
      sub: "placement-overruns",
      why: `${worst.item} was allocated ${worst.alloc_px} px and needs ${worst.need_px} px (${Math.round(worst.over_share * 100)}% over); ${page.overruns.length} of ${page.placements.length} placements on the page overrun`,
      // A page can be both: the box that holds the text is too small, and the sheet below it is
      // empty. Both facts are reported; the class names the one that breaks the placement.
      also:
        page.drawn_slack_px !== null && page.drawn_slack_share !== null && page.drawn_slack_share > SLACK_BY && page.next_material?.eligible
          ? "placement-opportunity"
          : null,
    };
  }
  // (a) the space accounting: the plan says the page is full and the drawing says it is not.
  if (
    page.claimed_free_share !== null &&
    page.claimed_free_share <= CALLED_FULL_BELOW &&
    page.drawn_slack_share !== null &&
    page.drawn_slack_share > SLACK_BY
  ) {
    return {
      cls: "geometry-defect",
      sub:
        page.used_px !== null && page.content_h_px !== null && page.used_px > page.content_h_px
          ? "accounting-exceeds-body"
          : "accounting-overstates",
      why: `the plan states ${page.claimed_free_px} px left of a ${page.body_room_px} px body (${Math.round(page.claimed_free_share * 100)}%) and the drawing leaves ${page.drawn_slack_px} px (${Math.round(page.drawn_slack_share * 100)}% of the body box)`,
      also: page.next_material?.eligible ? "placement-opportunity" : null,
    };
  }
  // (c) eligible material, room that existed, and the composer did not take it.
  const next = page.next_material;
  if (next && next.eligible && page.drawn_slack_px !== null) {
    const price = next.cost_px ?? page.opening_price_px;
    if (price !== null && page.drawn_slack_px >= price) {
      return {
        cls: "placement-opportunity",
        why: `${next.item} block ${next.block} printed on ${next.label} instead; the room here was ${page.drawn_slack_px} px and ${next.cost_px !== null ? `that block drew in ${price} px there` : `the composer prices the next opening at ${price} px`}`,
      };
    }
  }
  // (b) a rule in force says the page ends here. Each answer names the rule.
  if (page.final_source_block === null) {
    return { cls: "justified-ending", why: `the page prints no source block: it is the paper's ${page.role} page, and no material is owed to it` };
  }
  if (!next) {
    // Nothing the plan places follows this page. That is only "spent" if the source is spent:
    // a block the edition never prints is material too, and a page with room for it is the same
    // opportunity as any other.
    if (page.unprinted_blocks > 0) {
      const price = page.opening_price_px;
      if (price !== null && page.drawn_slack_px !== null && page.drawn_slack_px >= price) {
        return {
          cls: "placement-opportunity",
          why: `nothing more is placed after this page, but the edition never prints ${page.unprinted_blocks} of its ${page.material_blocks} source blocks; the room here was ${page.drawn_slack_px} px`,
        };
      }
      return {
        cls: "justified-ending",
        why: `the edition stops placing here and leaves ${page.unprinted_blocks} source blocks unprinted; the room here was ${page.drawn_slack_px} px, under the ${price} px price of an opening`,
      };
    }
    return { cls: "justified-ending", why: "every source block is printed and nothing follows this page" };
  }
  const price = next.cost_px ?? page.opening_price_px;
  return {
    cls: "justified-ending",
    why: `${page.reason.code} left ${page.drawn_slack_px} px; the next material (${next.item} block ${next.block}) ${price === null ? "has no measured price" : `needs ${price} px`}`,
  };
}

// ---------------------------------------------------------------------------------------------
// One snapshot and shape: the plan, the drawing and the material, joined per page.
// ---------------------------------------------------------------------------------------------
function ledgerFor(snapshot, shape, plan, material, drawing) {
  const { rows, openingPrice, openingFrom } = planRows(plan);
  const source = sourceBlocks(material);
  const blocksOf = new Map(source.map((item) => [item.item, item.blocks]));
  const order = rows.flatMap((row) => row.printed);
  // Distinct blocks, not pieces: a paragraph split across two pages prints twice under one
  // block number, and counting pieces would hide material that never printed at all.
  const printedKeys = new Set(order.map((entry) => `${entry.item}#${entry.block}`));
  // An item the plan **held** is material it accounts for by name, with a structured reason. It is
  // not room the page lost; the rest of the unprinted blocks are.
  const held = (plan.held ?? []).map((entry) => ({
    item: entry.item ?? null,
    title: entry.title ?? null,
    code: entry.reason?.code ?? null,
    params: entry.reason?.params ?? null,
  }));
  const heldItems = new Set(held.map((entry) => entry.item));
  // The plan also states blocks it **excluded**, each with a structured code and a reason: a
  // publisher's promotion, a platform prompt, a paid placement, a repeated picture, a divider.
  // Excluded material is material the plan accounts for, so it is not room a page lost.
  const exclusions = (plan.exclusions ?? []).map((entry) => ({
    kind: entry.kind ?? null,
    start: entry.start ?? null,
    end: entry.end ?? null,
    blocks: Number(entry.blocks ?? 0),
    code: entry.reason?.code ?? (entry.codes ?? [])[0] ?? null,
    why: entry.reason?.params?.why ?? null,
  }));
  const excludedBlocks = exclusions.reduce((sum, entry) => sum + entry.blocks, 0);
  const unprinted = [];
  const heldUnprinted = [];
  for (const item of source) {
    for (let block = 0; block < item.blocks; block += 1) {
      if (printedKeys.has(`${item.item}#${block}`)) continue;
      (heldItems.has(item.item) ? heldUnprinted : unprinted).push({ item: item.item, block });
    }
  }
  const materialBlocks = source.reduce((sum, item) => sum + item.blocks, 0);
  const drawnBy = new Map(drawing.pages.map((page) => [page.key, page]));
  const geometry = plan.geometry ?? {};

  const pages = rows.map((row) => {
    const { page } = row;
    const drawn = drawnBy.get(row.label) ?? null;
    const regions = page.regions ?? [];
    const bodyRoom = Number.isFinite(geometry.content_h) ? geometry.content_h - Number(page.reserve_px ?? 0) : null;
    const used = Number(page.used_px ?? 0);
    const free = bodyRoom === null ? null : bodyRoom - used;

    // A placement is a grid child that names an item. The plan's regions are in the same order:
    // the reader draws them in region order, so the bodies of each are the plan's own claim about
    // what that box contains, and the pair can be checked block by block.
    const placements = (drawn?.children ?? [])
      .filter((child) => child.item)
      .map((child, at) => {
        const region = regions[at] ?? null;
        const blocks = (region?.blocks?.body ?? [])
          .map((entry) => entry.block)
          .filter((block) => typeof block === "number");
        // The need is the ink where the browser drew it, and the scroll box when a placement drew
        // no ink at all. `scrollHeight` alone cannot be the need: a stretched grid item reports
        // its allocation as its scroll height, so a page that fits and a page that is empty would
        // both read as "content == box".
        const need = child.inkBottom === null ? child.scroll : child.inkBottom;
        return {
          item: child.item,
          role: child.role,
          region_role: region?.role ?? null,
          cls: child.cls,
          alloc_px: child.alloc,
          need_px: round(need),
          client_px: child.client,
          scroll_px: child.scroll,
          ink_bottom_px: child.inkBottom,
          body_top_px: child.bodyTop,
          body_bottom_px: child.bodyInkBottom,
          slack_px: round(child.alloc - need),
          over_share: child.alloc ? round(need / child.alloc - 1, 3) : 0,
          blocks,
          block_count: blocks.length,
          text: child.text,
        };
      });
    const overruns = placements.filter(
      (placement) => placement.alloc_px > 0 && placement.need_px !== null && placement.need_px > placement.alloc_px * (1 + OVER_BY)
    );

    const furniture = (drawn?.children ?? [])
      .filter((child) => !child.item)
      .map((child) => ({
        tag: child.tag,
        cls: child.cls,
        alloc_px: child.alloc,
        top_px: child.bodyTop,
        scroll_px: child.scroll,
        ink_bottom_px: child.bodyInkBottom,
        // Furniture that draws past its own band is its own defect: the page reserved a band and
        // the band could not hold what was put in it.
        over_px: child.bodyInkBottom === null ? null : round(child.bodyInkBottom - (child.bodyTop + child.alloc)),
        text: child.text,
      }));
    const furnitureDrawn = furniture.reduce((sum, one) => sum + (one.alloc_px ?? 0), 0);
    const furnitureOverflow = Math.max(0, ...furniture.map((one) => one.over_px ?? 0));

    // The body box as drawn, and the room left below the last placement. A sheet clips
    // (`overflow-hidden`), so a negative slack is ink the reader cannot see.
    const bodyBox = drawn ? round(drawn.grid.clientHeight - drawn.grid.padTop - drawn.grid.padBottom) : null;
    const bodyRoomDrawn = bodyBox === null ? null : round(bodyBox - furnitureDrawn);
    const placementBottoms = placements.map((placement) => placement.body_bottom_px).filter((value) => value !== null);
    const inkBottom = placementBottoms.length ? Math.max(...placementBottoms) : null;
    const slack = bodyBox === null || inkBottom === null ? null : round(bodyBox - inkBottom);

    // The material. The last block this page prints, and the next thing the edition printed.
    const lastPrinted = row.printed[row.printed.length - 1] ?? null;
    const lastAt = lastPrinted ? order.indexOf(lastPrinted) : -1;
    const nextPrinted =
      lastPrinted === null ? null : lastAt >= 0 ? order[lastAt + 1] ?? null : null;
    let next = null;
    if (nextPrinted) {
      const laterPage = nextPrinted.page !== page.number ? drawnBy.get(nextPrinted.label) ?? null : null;
      const holder = (laterPage?.children ?? []).find((child) => (child.item ?? "").startsWith(`${nextPrinted.item}:`)) ?? null;
      const holderBlocks = holder
        ? ((regionsOf(rows, nextPrinted.label) ?? [])[laterPage.children.filter((c) => c.item).indexOf(holder)]?.blocks?.body ?? [])
            .map((entry) => entry.block)
            .filter((block) => typeof block === "number")
        : [];
      // A drawn cost is exact only when the placement that holds the block holds nothing else.
      const exact = holder && holderBlocks.length === 1 && holderBlocks[0] === nextPrinted.block;
      const cost = exact ? round(holder.inkBottom === null ? holder.scroll : holder.inkBottom) : null;
      next = {
        item: nextPrinted.item,
        block: nextPrinted.block,
        role: nextPrinted.role,
        page: nextPrinted.page,
        label: nextPrinted.label,
        eligible: nextPrinted.page > page.number,
        cost_px: cost,
        cost_is_exact: Boolean(exact),
        holder_blocks: holderBlocks,
      };
    }

    const record = {
      page: page.number,
      label: row.label,
      role: page.role,
      item: page.item,
      movement: page.movement ?? null,
      plan_regions: regions.filter((region) => ((region.blocks?.body ?? []).length > 0)).length,
      plan_device_regions: regions
        .filter((region) => ((region.blocks?.body ?? []).length === 0))
        .map((region) => region.role ?? "device"),
      // Room: the plan's body box, and the box the browser drew.
      content_h_px: round(Number.isFinite(geometry.content_h) ? geometry.content_h : null),
      body_room_px: round(bodyRoom),
      body_room_share_of_page: bodyRoom !== null && drawn ? round(bodyRoom / drawn.layout.height, 3) : null,
      drawn_body_box_px: bodyBox,
      drawn_body_room_px: bodyRoomDrawn,
      // What the page used and what it left, by both accounts. The composer states the room it
      // thought was left at the break (`reason.params.room_px`) on the pages that broke on
      // capacity; where it does not, the plan's own arithmetic is the only claim there is.
      used_px: round(used),
      free_px: round(free),
      plan_fill_share: bodyRoom ? round(used / bodyRoom, 3) : null,
      claimed_free_px: round(Number.isFinite(Number(page.reason?.params?.room_px)) ? Number(page.reason.params.room_px) : free),
      claimed_free_share: bodyRoom
        ? round((Number.isFinite(Number(page.reason?.params?.room_px)) ? Number(page.reason.params.room_px) : free) / bodyRoom, 3)
        : null,
      // What the drawing occupies: the furthest placement ink below the body box's top.
      body_ink_bottom_px: round(inkBottom),
      drawn_slack_px: slack,
      body_overflow_px: slack === null ? null : round(-slack),
      drawn_slack_share: bodyBox && slack !== null ? round(slack / bodyBox, 3) : null,
      sheet_ink: drawn?.sheetInk ?? null,
      sheet_height_px: drawn?.layout.height ?? null,
      furniture: {
        reserve_px: round(Number(page.reserve_px ?? 0)),
        role: page.role ?? null,
        movement: page.movement ?? null,
        named_reserve: (geometry.reserve ?? {})[page.role ?? ""] ?? null,
        drawn_in_flow_px: round(furnitureDrawn),
        drawn_over_reserve_px: round(furnitureDrawn - Number(page.reserve_px ?? 0)),
        drawn_overflow_px: round(furnitureOverflow),
        items: furniture,
      },
      grid: {
        columns_plan: page.grid?.columns ?? null,
        characters_plan: page.grid?.characters ?? null,
        span_plan: page.grid?.span ?? null,
        row_px_drawn: drawn?.grid.rowPx ?? null,
        rows_drawn: drawn?.grid.rows ?? null,
      },
      placements,
      overruns: overruns.map(({ item, alloc_px, need_px, scroll_px, over_share }) => ({
        item,
        alloc_px,
        need_px,
        scroll_px,
        over_share,
        over_px: round((need_px ?? 0) - (alloc_px ?? 0)),
      })),
      reason: { kind: page.reason?.kind ?? null, code: page.reason?.code ?? null, params: page.reason?.params ?? null },
      // The composer's own four-step name for the hole (`placement.py:_step_code`): a page that
      // ended because its item ran out is called `page.paced-short` there, whether or not a next
      // story existed. Recorded so the label can be argued with, not trusted.
      page_code: page.reason?.code === "break.source-exhausted" ? "page.paced-short" : null,
      remainder: { px: round(page.remainder_px ?? null), use: page.remainder_use ?? null },
      final_source_block: lastPrinted
        ? {
            item: lastPrinted.item,
            block: lastPrinted.block,
            role: lastPrinted.role,
            blocks_in_item: blocksOf.get(lastPrinted.item) ?? null,
            item_spent: blocksOf.get(lastPrinted.item) !== undefined && lastPrinted.block >= blocksOf.get(lastPrinted.item) - 1,
          }
        : null,
      next_material: next,
      unprinted_blocks: unprinted.length,
      material_blocks: materialBlocks,      // A page with no plan region that still draws a placement prints a block the edition's own
      // device chose (the index, the close). The plan's `printed` list cannot see it.
      prints_outside_regions: regions.length === 0 && placements.length > 0,
      opening_price_px: openingPrice,
      sampled: wantPages ? wantPages.has(row.label) : true,
      measured: drawn !== null,
      drawn: drawn ? { ready: drawn.ready, off: drawn.off, layout: drawn.layout, rendered: drawn.rendered } : null,
    };
    const verdict = classify(record);
    return { ...record, class: verdict.cls, class_sub: verdict.sub ?? null, class_also: verdict.also ?? null, class_why: verdict.why };
  });

  const counts = {};
  for (const row of pages) counts[row.class] = (counts[row.class] ?? 0) + 1;
  const sampled = pages.filter((page) => page.sampled);
  return {
    snapshot,
    shape,
    route: `${ROUTE}?snapshot=${snapshot}&shape=${shape}&chrome=0`,
    viewport: `${VIEWPORT.width}x${VIEWPORT.height}, deviceScaleFactor ${VIEWPORT.deviceScaleFactor}`,
    plan_pages: plan.pages?.length ?? 0,
    drawn_pages: drawing.pages.length,
    scale: drawing.scale,
    opening_price: { px: openingPrice, from: openingFrom },
    material_blocks: materialBlocks,
    printed_blocks: order.length,
    printed_distinct_blocks: printedKeys.size,
    unprinted: {
      count: unprinted.length,
      held_count: heldUnprinted.length,
      blocks: unprinted,
      held_blocks: heldUnprinted,
    },
    held,
    exclusions: { count: excludedBlocks, entries: exclusions },
    missing_grid: (plan.pages ?? []).filter((page) => !page.grid).map((page) => page.number),
    counts,
    sampled_counts: sampled.reduce((acc, page) => ({ ...acc, [page.class]: (acc[page.class] ?? 0) + 1 }), {}),
    pages,
  };
}

function regionsOf(rows, label) {
  return rows.find((row) => row.label === label)?.page.regions ?? null;
}

// ---------------------------------------------------------------------------------------------
const readJson = (file) => JSON.parse(fs.readFileSync(path.resolve(file), "utf8"));
const run = (command) => {
  try {
    return execSync(command, { encoding: "utf8" }).trim();
  } catch {
    return null;
  }
};

async function main() {
  const output = {
    schema: 1,
    generated_at: new Date().toISOString(),
    head: run("git rev-parse HEAD"),
    // The tree is the record: the reader is served from the working tree, so a dirty diff is part
    // of what these numbers describe and a commit hash on its own is not.
    dirty: (run("git status --porcelain") ?? "").split("\n").filter(Boolean),
    reader_diff_sha256: createHash("sha256")
      .update((run("git diff HEAD -- frontend/src/lib frontend/scripts") ?? "") + (run("git ls-files --others --exclude-standard frontend/src/lib frontend/scripts") ?? ""))
      .digest("hex"),
    // The three files that decide a placement's box, as they were on disk when this ran. The dev
    // server serves the working tree, so the hash of the commit alone does not say what was drawn.
    reader_sources: Object.fromEntries(
      ["frontend/src/lib/layout/fromPlan.ts", "frontend/src/lib/layout/page.ts", "frontend/src/lib/reader/PlacedSheet.svelte"]
        .filter((file) => fs.existsSync(file))
        .map((file) => [file, createHash("sha256").update(fs.readFileSync(file)).digest("hex")])
    ),
    targets: [],
  };

  for (const target of targets) {
    const [snapshot, shape] = target.split(":");
    const planPath = `harness-local/slice/out/${snapshot}/plan-${shape}.json`;
    const materialPath = MATERIAL[snapshot];
    if (!fs.existsSync(planPath)) {
      output.targets.push({ snapshot, shape, error: `no plan at ${planPath}` });
      continue;
    }
    if (!materialPath || !fs.existsSync(materialPath)) {
      output.targets.push({ snapshot, shape, error: `no material for ${snapshot}` });
      continue;
    }
    const plan = readJson(planPath);
    const url = `${ROUTE}?snapshot=${snapshot}&shape=${shape}&chrome=0`;
    process.stderr.write(`drawing ${url}\n`);
    // A dev server mid-recompile serves an error page, or a page whose modules have not settled.
    // One retry, and then say so: a snapshot of the wrong page is worse than a missing one.
    let result = null;
    for (let attempt = 1; attempt <= 3 && result === null; attempt += 1) {
      try {
        result = await draw(url, plan.geometry?.page_w ?? 0);
      } catch (error) {
        process.stderr.write(`  attempt ${attempt}: ${String(error.message).slice(0, 160)}\n`);
        await new Promise((resolve) => setTimeout(resolve, 4000));
      }
    }
    if (result === null) {
      output.targets.push({ snapshot, shape, error: "the reader did not draw the edition" });
      continue;
    }
    const { after, wokeChanged } = result;
    const ledger = ledgerFor(snapshot, shape, plan, readJson(materialPath), after);
    ledger.woke_changed = wokeChanged;
    ledger.plan_path = planPath;
    ledger.plan_sha256 = createHash("sha256").update(fs.readFileSync(planPath)).digest("hex");
    ledger.plan_material_sha256 = plan.material_sha256 ?? null;
    output.targets.push(ledger);
  }

  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, `${JSON.stringify(output, null, 1)}\n`);

  for (const ledger of output.targets) {
    if (ledger.error) {
      console.log(`${ledger.snapshot}/${ledger.shape}: ${ledger.error}`);
      continue;
    }
    console.log(`\n${ledger.snapshot} ${ledger.shape} — ${ledger.drawn_pages} pages, sheet drawn at ${ledger.scale}`);
    console.log(
      `  ${"pg".padEnd(4)}${"role".padEnd(8)}${"room".padStart(7)}${"used".padStart(7)}${"fill".padStart(6)}${"slack".padStart(7)}${"reserve".padStart(8)}${"drawn".padStart(7)}  ${"alloc/need".padEnd(20)}${"class".padEnd(21)}why`
    );
    for (const page of ledger.pages) {
      if (!page.sampled) continue;
      const pairs = page.placements.map((p) => `${p.alloc_px}/${p.need_px}`).join(" ");
      console.log(
        `  ${page.label.padEnd(4)}${String(page.role).padEnd(8)}${String(page.body_room_px).padStart(7)}${String(page.used_px).padStart(7)}${String(page.plan_fill_share).padStart(6)}${String(page.drawn_slack_px).padStart(7)}${String(page.furniture.reserve_px).padStart(8)}${String(page.furniture.drawn_in_flow_px).padStart(7)}  ${pairs.padEnd(20)}${`${page.class}${page.class_sub ? `/${page.class_sub}` : ""}`.padEnd(21)} ${page.class_why}`
      );
    }
    console.log(`  counts (all pages): ${JSON.stringify(ledger.counts)}`);
  }
  console.log(`\nwrote ${outPath}`);
}

await main();
