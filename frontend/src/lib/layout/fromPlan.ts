/**
 * A plan draws in the reader: one pure adapter from `intent`'s plan to the
 * reader's `Edition` (TASK-DK0310).
 *
 * The plan is the new engine's paper: pages, each with its own `grid`, its
 * regions, and the rows those regions print. The reader's model already holds
 * every field this needs — `PageGeometry`, `Placement`, `BodyBlock`, `Reason` —
 * so this file maps and never guesses. Where the plan has no field the reader
 * wants, it says so in `PlanNotes` and derives the value from the plan's own
 * numbers, or refuses with `PlanRefusal`.
 *
 * **The split a page break makes is the plan's, not this file's.** A paragraph
 * the paginator continued prints on two pages: both rows carry the whole text
 * and a `part` naming the pieces, the line the first half ends on, and the lines
 * each half draws (`intent.plan`, from `pagination.paragraph.continued`). This
 * cuts each row down to its own piece and puts those line numbers on the block,
 * so the reader meets a sentence once, cut where the plan cut it. The surface
 * may not cut again: a second cut is a second author of one decision.
 *
 * **The two fields a plan does not carry, and what this does about them.**
 *
 * 1. `Placement.lines` — the rows a row takes. The plan states a page's
 *    `used_px`, its `reserve_px` and its `grid`, but not a per-row height. This
 *    derives lines from the row's own text and the *page's* measure: the plan's
 *    `grid.column_w` and `geometry.line_px` say how many characters a line holds
 *    and how tall a line is, which is the same arithmetic the planner's own
 *    estimate uses. It is an estimate and `PlanNotes.rowsAreEstimated` says so.
 *    It is never a fabricated height: no row is invented that the plan does not
 *    print. The one exception is a continued half: the plan states its lines and
 *    this copies them, so the drawn half and the stated half cannot disagree.
 * 2. `sectionKey` — the plan's unit is a story (`pages[].item`) printing on
 *    pages; the reader's unit is a section. One section per story, titled with
 *    the story's own title, is the mapping that keeps a running head and an
 *    index entry honest.
 *
 * Nothing here composes, fetches, or writes. The caller hands it parsed local
 * JSON and gets a DTO.
 */
import type {
  BlockPart,
  BodyBlock,
  Edition,
  EditionItem,
  PageContract,
  PageGeometry,
  Placement,
  Reason
} from './types';

/** What a plan page states, as far as this adapter reads it. */
interface PlanGrid {
  columns: number;
  column_w: number;
  gutter: number;
  measure_w: number;
  characters: number;
  span?: number;
}

interface PlanRow {
  kind?: string;
  text?: string;
  items?: string[];
  url?: string;
  alt?: string;
  block?: number;
  part?: {
    index?: number;
    of?: number;
    split_after_lines?: number;
    split_offset_utf16?: number | null;
    lines?: number;
  } | null;
  note?: boolean;
  plate?: boolean;
}

interface PlanRegion {
  role?: string;
  /**
   * The item this placement's words belong to. A page can carry a second placement (`role:
   * "opening"`, DK0341) with its own item; keying a region's blocks by the page dropped them.
   */
  item?: string;
  span?: number;
  continued?: boolean;
  repeat?: boolean;
  pull_quote?: string | null;
  blocks?: { title?: string; label?: string | null; kind?: string; deck?: string; source?: string; body?: PlanRow[] };
}

export interface PlanPage {
  number: number;
  role: string;
  item: string;
  grid?: PlanGrid | null;
  regions?: PlanRegion[];
  /** The head size this page's furniture reserved, in px (`DK0338`): null when it states none. */
  head_px?: number | null;
  /** Rows the page reserves for the nameplate: 8 on a front, 0 on a reading page. */
  masthead_rows?: number | null;
  /** The stories the edition could not fit, as doors (`briefs.py`, TASK-DK0297/0336). */
  briefs?: PlanBrief[];
  /** The contents of the edition: what leads, what is inside, what was held (`DK0340`). */
  index?: {
    lead?: { title?: string; page?: number | null; kind?: string | null } | null;
    inside?: { title?: string; page?: number | null }[];
    held?: { title?: string; page?: number | null; reason?: { code?: string } | null }[];
  } | null;
  /** The stories held for length, as the plan's ledger states them. Read, never rewritten. */
  held?: { item: string; title: string; reason: { kind: string; code: string } }[];
  running_title?: string | null;
  section?: string | null;
  opens?: boolean;
  continued_from_page?: number | null;
  reserved?: string | null;
}

/**
 * One block the plan printed in pieces, and the piece each page holds.
 *
 * `split` is the plan's `split_after_lines`: lines printed before the cut, from
 * the block's start. `lines` is what each piece draws, by its 1-based index.
 */
interface BlockParts {
  /** Pieces the block prints in, as the plan states it. */
  of: number;
  split: number;
  /** Where the cut falls in the block's text, in UTF-16 units; null when the plan states none. */
  offset: number | null;
  lines: Map<number, number>;
}

/**
 * One brief: the source's own title and deck, and the item's own URL.
 *
 * A close page carries no regions, so before TASK-DK0336 the product reader drew nothing for the
 * stories the paper could not fit - the slice drew the links and the product did not. The adapter
 * turns each row into an item with a `door` placement, which is how the sheet draws it.
 */
export interface PlanBrief {
  item: string;
  title: string;
  summary?: string | null;
  summary_absent?: boolean;
  url?: string | null;
  source?: string | null;
}

export interface Plan {
  schema?: number;
  title?: string;
  label?: string;
  geometry: {
    format?: string;
    widthPx?: number;
    heightPx?: number;
    page_w: number;
    page_h: number;
    content_w: number;
    content_h: number;
    line_px: number;
    font_px: number;
    columns?: number;
    gutter?: number;
    text_w?: number;
  };
  pages: PlanPage[];
  held?: { item: string; title: string; reason: Reason }[];
  stance?: { name?: string; label?: string } | null;
  lead?: { item?: string; title?: string } | null;
  [key: string]: unknown;
}

/**
 * What the adapter could not copy exactly. The route prints this beside the
 * paper: a reader looking at an estimate is told it is one.
 */
export interface PlanNotes {
  /** Lines per row are derived from the row's text and the page's measure. */
  rowsAreEstimated: boolean;
  /** Section keys are the plan's stories, not the legacy composer's sections. */
  sectionsAreStories: boolean;
  /** Pages the plan names that carry no rows: drawn as a stated empty page. */
  emptyPages: number[];
  /** What the plan holds back, so the note can say it rather than drop it. */
  held: { title: string; code: string }[];
}

/** The plan cannot be drawn in the reader, and the reason is part of the answer. */
export class PlanRefusal extends Error {
  constructor(
    readonly code: 'grid-missing' | 'pages-missing' | 'geometry-missing',
    readonly detail: string
  ) {
    super(`${code}: ${detail}`);
    this.name = 'PlanRefusal';
  }
}

export interface AdaptedPlan {
  edition: Edition;
  notes: PlanNotes;
}

/** "A1", "A2", … "B1" past 26 pages: the composer's own page alphabet. */
export function pageLabel(index: number): string {
  const letter = String.fromCharCode(65 + Math.floor(index / 26) % 26);
  return `${letter}${(index % 26) + 1}`;
}

const KIND: Record<string, BodyBlock['kind']> = {
  paragraph: 'paragraph',
  heading: 'heading',
  list: 'list',
  quote: 'quote',
  code: 'code',
  image: 'image'
};

/** One plan row as the reader's block, or null when it draws nothing. */
function blockOf(row: PlanRow, parts?: BlockParts): BodyBlock | null {
  const kind = row.kind ?? '';
  const text = (row.text ?? '').trim();
  if (kind === 'image') {
    return row.url ? { kind: 'image', url: row.url, alt: row.alt ?? '' } : null;
  }
  if (kind === 'list') {
    const items = (row.items ?? []).filter((entry) => entry.trim().length > 0);
    return items.length ? { kind: 'list', ordered: false, items } : null;
  }
  if (!text) return null;
  if (kind === 'heading') return { kind: 'heading', level: 2, text };
  if (kind === 'quote') return { kind: 'quote', text };
  if (kind === 'code') return { kind: 'code', text };
  // A continued paragraph's row carries the whole text and the piece this page
  // prints. The piece's words are the drawn words (TASK-DK0321).
  const piece = partText(text, row.part?.index, parts);
  return piece ? { kind: 'paragraph', text: piece.text, part: piece.part } : { kind: 'paragraph', text };
}

/**
 * Every block this plan split, keyed by the story and the block it belongs to.
 *
 * A block index is only meaningful inside its own story's body, so the key is
 * the pair — the same rule the ledger uses to join two halves back into one
 * block. The numbers are the plan's own: this map reads them and decides
 * nothing.
 */
function collectParts(pages: PlanPage[]): Map<string, BlockParts> {
  const found = new Map<string, BlockParts>();
  for (const page of pages) {
    for (const region of page.regions ?? []) {
      for (const row of region.blocks?.body ?? []) {
        const part = row.part;
        const index = Math.round(Number(part?.index));
        if (!part || !Number.isFinite(index) || index < 1 || typeof row.block !== 'number') continue;
        const key = `${region.item ?? page.item}#${row.block}`;
        const entry = found.get(key) ?? {
          of: 0,
          split: 0,
          offset: null,
          lines: new Map<number, number>()
        };
        entry.split = Math.max(entry.split, Math.round(Number(part.split_after_lines) || 0));
        const offset = Math.round(Number(part.split_offset_utf16));
        if (entry.offset === null && Number.isFinite(offset) && offset >= 0) entry.offset = offset;
        entry.lines.set(index, Math.max(1, Math.round(Number(part.lines) || 0)));
        entry.of = Math.max(entry.of, index, Math.round(Number(part.of) || 0));
        found.set(key, entry);
      }
    }
  }
  return found;
}

/** The character a cut at `fraction` of the text falls on, at a word boundary. */
function cutAtWord(text: string, fraction: number): number {
  const target = Math.round(text.length * Math.min(1, Math.max(0, fraction)));
  if (target <= 0 || target >= text.length) return target;
  // A paragraph breaks between words, not inside one: the last space at or before
  // the target is the nearest cut the plan's line can mean. Ties take the earlier
  // one, so no piece can come out empty.
  const closer = [text.lastIndexOf(' ', target), text.indexOf(' ', target)]
    .filter((at) => at > 0 && at < text.length)
    .sort((a, b) => Math.abs(a - target) - Math.abs(b - target))[0];
  return closer ?? target;
}

/**
 * A cut moved off a position that would break one written character in two.
 *
 * The plan states the cut in UTF-16 units and this class cuts where it says. Two
 * positions cannot be drawn as a line start, and both are moved *back* to the
 * start of the character they sit in, so the halves still join exactly: between a
 * base letter and its combining mark (`e` + U+0301), and between the two halves of
 * a surrogate pair (an emoji). Neither loses a character; the first would print a
 * bare accent at the top of the next piece, the second a broken glyph.
 */
function drawnCut(text: string, at: number): number {
  let cut = Math.max(0, Math.min(text.length, at));
  if (cut > 0 && cut < text.length) {
    const inside = text.charCodeAt(cut);
    const before = text.charCodeAt(cut - 1);
    const halfPair = before >= 0xd800 && before <= 0xdbff && inside >= 0xdc00 && inside <= 0xdfff;
    if (halfPair || /\p{M}/u.test(text[cut])) cut -= 1;
  }
  while (cut > 0 && /\p{M}/u.test(text[cut])) cut -= 1;
  return cut;
}

/**
 * This page's piece of a block the plan split, from the plan's own numbers.
 *
 * The plan states where the cut is, in UTF-16 units, and that number is the cut:
 * the words before it print on the first piece and the words after it on the next.
 * A plan that states lines but no offset (an older plan, or a fixture built by
 * hand) is cut at the same fraction of the text its lines state, at a word
 * boundary — the best a line count can say. Either way the halves join back into
 * the whole text with the one space the cut stands for.
 */
function partText(
  text: string,
  index: number | undefined,
  parts: BlockParts | undefined
): { text: string; part: BlockPart } | null {
  const at = Math.round(Number(index));
  if (!parts || !Number.isFinite(at) || at < 1 || at > parts.of) return null;
  const after = [...parts.lines.entries()].filter(([piece]) => piece > 1);
  const total = parts.split + after.reduce((sum, [, drawn]) => sum + drawn, 0);
  if (total <= 0) return null;
  const before = at === 1 ? 0 : parts.split + after.filter(([piece]) => piece < at).reduce((sum, [, drawn]) => sum + drawn, 0);
  const drawn = parts.lines.get(at) ?? 1;
  const exact = parts.offset !== null && parts.offset > 0 && parts.offset <= text.length ? drawnCut(text, parts.offset) : null;
  const from = exact === null ? cutAtWord(text, before / total) : at === 1 ? 0 : exact;
  const to =
    exact !== null ? (at === parts.of ? text.length : exact) : at === parts.of ? text.length : cutAtWord(text, (before + drawn) / total);
  return {
    text: text.slice(from, to).trim(),
    part: { index: at, of: parts.of, splitAfterLines: parts.split, splitOffsetUtf16: parts.offset, lines: drawn }
  };
}

/**
 * Where each page sits in its story: the plan's own page list, not a flag.
 *
 * `region.continued` says only that a page continues something. The piece's
 * number and the story's piece count are the pages the story prints on, which
 * the plan states by printing them.
 */
/**
 * Where a **placement** sits in its own item's run of pages (TASK-DK0343).
 *
 * `pagePieces` answers for the page's primary item, and a page can open a second one: page 2 of a
 * three-page case is part 2 of A and part 1 of B, and a reader that shows a title only on part 1
 * hid B's headline on the page the shared-page model exists for. A region that states
 * `continued: false` opens its item; any other placement of it continues.
 */
function placementPiece(
  pages: PlanPage[],
  index: number,
  item: string,
  region: PlanRegion
): { part: number; parts: number } {
  const carriers = pages.filter(
    (page) => page.item === item || (page.regions ?? []).some((row) => row.item === item)
  );
  const at = carriers.findIndex((page) => pages.indexOf(page) === index);
  const opens = region.continued === false;
  return { part: opens ? 1 : Math.max(1, at + 1), parts: Math.max(1, carriers.length) };
}

function pagePieces(pages: PlanPage[]): Map<number, { part: number; parts: number }> {
  const byItem = new Map<string, number[]>();
  pages.forEach((page, index) =>
    byItem.set(page.item, [...(byItem.get(page.item) ?? []), index])
  );
  const found = new Map<number, { part: number; parts: number }>();
  for (const list of byItem.values()) {
    list.forEach((index, at) => found.set(index, { part: at + 1, parts: list.length }));
  }
  return found;
}

/**
 * The lines a row takes on its own page, from the plan's numbers.
 *
 * `characters` is the page's column at the body step (`grid.characters`), and
 * `line_px` is the plan's line height. A picture takes the rows its declared box
 * costs, which the plan does state (`picture_boxes` are the drawn height).
 */
function linesOf(block: BodyBlock, page: PlanGrid, linePx: number): number {
  if (block.kind === 'image') return Math.max(1, Math.round((page.column_w * 0.66) / linePx));
  const text = block.kind === 'list' ? block.items.join(' ') : block.text;
  const perLine = Math.max(1, Math.floor(page.characters));
  return Math.max(1, Math.ceil(text.length / perLine));
}

const CONTRACT: PageContract = {
  mastheadRows: 0,
  sectionBandRows: 0,
  sharedLabelRows: 0,
  panelHeaderRows: 0,
  panelFooterRows: 0,
  entryMax: 0,
  typePx: { body: 15, headline: 30, label: 10, micro: 9 },
  typeLadder: [15],
  textColumnsMinSpan: 6,
  plateAspect: null,
  brief: { headlineLines: 2, bodyLines: 4 }
};

/**
 * A plan as the reader's `Edition`.
 *
 * Refuses rather than guesses: a page with no `grid` cannot be drawn, because
 * the grid *is* the page's width — and a fabricated one would draw a paper the
 * plan did not compose. `long-read`'s `plan-a4.json` written before Phase B is
 * exactly that case.
 */
export function editionFromPlan(plan: Plan): AdaptedPlan {
  const pages = plan.pages ?? [];
  if (pages.length === 0) {
    throw new PlanRefusal('pages-missing', 'the plan has no pages: nothing to draw');
  }
  const geometry = plan.geometry;
  if (!geometry || !Number.isFinite(geometry.content_w)) {
    throw new PlanRefusal('geometry-missing', 'the plan states no page box');
  }
  const linePx = geometry.line_px > 0 ? geometry.line_px : 22;
  const linePxPerRow = linePx;

  const perPage: Record<string, Omit<PageGeometry, 'page' | 'pages' | 'contract'>> = {};
  const items: EditionItem[] = [];
  const emptyPages: number[] = [];
  // The plan's own splits and story pieces, read once for the whole edition.
  const parts = collectParts(pages);
  const pieces = pagePieces(pages);

  pages.forEach((page, index) => {
    const label = pageLabel(index);
    const pagePiece = pieces.get(index) ?? { part: 1, parts: 1 };
    const grid = page.grid;
    if (!grid || !Number.isFinite(grid.columns) || grid.columns < 1) {
      throw new PlanRefusal(
        'grid-missing',
        `page ${page.number} (${label}) states no grid: the drawing would have to invent its columns`
      );
    }
    perPage[label] = {
      columns: grid.columns,
      headPx: Number.isFinite(Number(page.head_px)) && Number(page.head_px) > 0 ? Number(page.head_px) : null,
      mastheadRows: Math.max(0, Math.round(Number(page.masthead_rows ?? 0)) || 0),
      gutterPx: grid.gutter,
      widthPx: geometry.page_w,
      heightPx: geometry.page_h,
      contentWidthPx: grid.measure_w,
      contentHeightPx: geometry.content_h
    };

    // The rows the plan reserved for the page's furniture come first: the nameplate sits in them,
    // so the first item starts below them. Starting at 0 left `headRows` 0 and the nameplate was
    // never drawn, for a plan that had reserved eight rows for it (DK0338).
    let row = perPage[label]?.mastheadRows ?? 0;
    let wrote = 0;
    for (const region of page.regions ?? []) {
      // The placement's own item (DK0341): a shared page carries a second placement with its own
      // blocks, and resolving them against the page's item dropped every row of it.
      const owner = region.item ?? page.item;
      // A placement's part is its own item's: a shared page is two parts, not one.
      const piece = region.item
        ? placementPiece(pages, index, owner, region)
        : pagePiece;
      const body = region.blocks?.body ?? [];
      const blocks: BodyBlock[] = [];
      let lines = 0;
      for (const entry of body) {
        const block = blockOf(
          entry,
          typeof entry.block === 'number' ? parts.get(`${owner}#${entry.block}`) : undefined
        );
        if (!block) continue;
        blocks.push(block);
        // A continued half's lines are the plan's (no second estimate); every other
        // row's are derived from its text and the page's measure.
        const stated = Math.round(Number(entry.part?.lines));
        lines += Number.isFinite(stated) && stated > 0 ? stated : linesOf(block, grid, linePxPerRow);
      }
      if (blocks.length === 0) continue;
      const title = (region.blocks?.title ?? '').trim();
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: grid.columns,
        rowSpan: Math.max(1, lines),
        lines: Math.max(1, lines),
        sectionKey: owner,
        blockKey: owner,
        role: page.role ?? region.role ?? null,
        headPx: perPage[label]?.headPx ?? null,
        part: piece.part,
        parts: piece.parts,
        blockStart: 0,
        blockEnd: blocks.length,
        continuesOnPage: null,
        continuedFromPage:
          page.continued_from_page == null ? null : pageLabel(page.continued_from_page - 1)
      };
      items.push({
        sectionKey: owner,
        position: items.length,
        type: 'article',
        title: title || (page.opens ? page.section ?? null : null),
        url: null,
        publishedAt: null,
        source: (region.blocks?.source ?? '').trim() || (page.section ?? ''),
        body: blocks,
        pullQuote: (region.pull_quote ?? undefined) || undefined,
        reasons: [],
        placement
      });
      row += placement.rowSpan;
      wrote += 1;
    }
    // The index: the plan fills `index` after every sheet exists, so its page numbers are the
    // printed ones. The drawer that prints them is the reader's half, which is why these rows are
    // not regions (TASK-DK0340). A held story states `page: null` and a reason: it lists without
    // pretending to be printed.
    const contents = page.index;
    if (contents) {
      const rows: string[] = [];
      for (const row of contents.inside ?? []) {
        rows.push(`${row.page ?? '—'}\u00a0 ${row.title ?? ''}`.trim());
      }
      for (const row of contents.held ?? []) {
        const why = String(row.reason?.code ?? 'held').replace(/held\./, '').replace(/-/g, ' ');
        rows.push(`not in this edition\u00a0 ${row.title ?? ''} (${why})`);
      }
      const said = rows.join(' · ');
      const placement: Placement = {
        page: label, row, col: 0, colSpan: 1, rowSpan: 3, lines: 3,
        sectionKey: page.item, blockKey: `${page.item}#index`, role: 'index',
        part: 1, parts: 1, blockStart: null, blockEnd: null,
        continuesOnPage: null, continuedFromPage: null
      };
      items.push({
        sectionKey: page.item, position: items.length, type: 'article',
        title: 'Inside this edition', url: null, publishedAt: null, source: '',
        summary: said, body: [], reasons: [], placement
      });
      row += 3;
      wrote += 1;
    }
    // The close page's own rows: what the edition did, what it held, and that it ends. They are
    // not regions, so before TASK-DK0342 the page drew nothing at all.
    const counts = (page as { counts?: Record<string, unknown> }).counts;
    const ledger = (page as { list?: { title?: string }[] }).list ?? [];
    if (page.role === 'close' && (counts || ledger.length)) {
      const said: string[] = [];
      if (counts) {
        const pages = Number(counts.edition_pages ?? 0);
        const blocks = Number(counts.blocks ?? 0);
        const held = Number(counts.held ?? 0);
        said.push(`${pages} pages · ${blocks} source blocks · ${held} held`);
      }
      for (const row of ledger) if (row.title) said.push(row.title);
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: 1,
        rowSpan: 2,
        lines: 2,
        sectionKey: page.item,
        blockKey: `${page.item}#close`,
        role: 'close',
        part: 1,
        parts: 1,
        blockStart: null,
        blockEnd: null,
        continuesOnPage: null,
        continuedFromPage: null
      };
      items.push({
        sectionKey: page.item,
        position: items.length,
        type: 'article',
        title: 'This edition',
        url: null,
        publishedAt: null,
        source: '',
        summary: said.join(' · '),
        body: [],
        reasons: [],
        placement
      });
      row += 2;
      wrote += 1;
    }
    // The stories held for length: a row a reader can open, on the page that states what the
    // edition did not print. A door is not a printed story - it stays `held` in the plan (`the
    // close page's own `held` rows) and the reader counts it as a door, not as a page of text.
    for (const brief of page.briefs ?? []) {
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: 1,
        rowSpan: 3,
        lines: 3,
        sectionKey: page.item,
        blockKey: `${page.item}#door-${brief.item}`,
        role: 'door',
        part: 1,
        parts: 1,
        blockStart: null,
        blockEnd: null,
        continuesOnPage: null,
        continuedFromPage: null
      };
      items.push({
        sectionKey: page.item,
        position: items.length,
        type: 'article',
        title: brief.title,
        url: (brief.url ?? '').trim() || null,
        publishedAt: null,
        source: (brief.source ?? '').trim(),
        summary: (brief.summary ?? '').trim() || undefined,
        body: [],
        reasons: [],
        placement
      });
      row += 3;
      wrote += 1;
    }
    if (wrote === 0) emptyPages.push(index + 1);
  });

  const sections = [...new Set(pages.map((page) => page.item))].map((key) => {
    const first = pages.find((page) => page.item === key);
    const title = (first?.running_title ?? '').trim() || (first?.section ?? '').trim() || key;
    return { key, title, span: 12, style: 'list' };
  });

  const edition: Edition = {
    paperName: (plan.title ?? '').trim() || 'The Daily Tea',
    number: 1,
    localDate: new Date(0).toISOString().slice(0, 10),
    composedAt: new Date(0).toISOString(),
    timezone: 'UTC',
    status: 'ready',
    layout: { schema: 3, name: 'intent-plan', sections },
    items,
    pageCount: pages.length,
    geometry: { page: pageLabel(0), ...perPage[pageLabel(0)], pages: perPage },
    typeSpec: {
      family: 'serif',
      weight: 400,
      sizePx: geometry.font_px > 0 ? geometry.font_px : 15,
      leadingPx: linePxPerRow,
      columnPx: pages[0]?.grid?.column_w ?? geometry.content_w
    }
  };

  return {
    edition,
    notes: {
      rowsAreEstimated: true,
      sectionsAreStories: true,
      emptyPages,
      held: (plan.held ?? []).map((entry) => ({ title: entry.title, code: entry.reason.code }))
    }
  };
}
