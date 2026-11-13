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
import { plateAndCuts } from './page';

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
  /** The box the plan charged this picture, in page pixels (`_page_boxes`). */
  height_px?: number | null;
  width_px?: number | null;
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
  /**
   * The whole head this region actually draws, from the composer: the title at the stance's step,
   * the deck at its own, and the attribution line (`furniture.head_block`).
   *
   * It is stated so the sheet stops re-deriving it. `headRows` below guessed a 1.2 leading because
   * the plan stated only a size, and the audit measured the cost: on `long-read` A4 p1 the headline
   * is 108.1px tall and the sheet drew it inside the body's **first 22.5px row**, because the head's
   * rows were never in the placement's span. `ceil(h_px / row_px)` is that span.
   */
  head?: {
    step?: string;
    px?: number;
    lines?: number;
    /** The line box the composer charged, px. Never re-derived from `px` (DK0346). */
    line_px?: number;
    /** The head's whole box: `line_px x lines`, deck and attribution included. */
    h_px?: number;
    measure_px?: number;
    /** The deck's height inside `h_px`; absent when the source states no deck. */
    deck_h_px?: number;
    /** The attribution's height inside `h_px`. */
    attribution_px?: number;
  } | null;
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
    if (!row.url) return null;
    // The plan states the box it charged the picture; a sheet that draws its own box reserves a
    // height the composer did not pay for. A row that states none keeps the legacy float.
    const width = Number(row.width_px);
    const height = Number(row.height_px);
    const box = width > 0 && height > 0 ? { width, height } : undefined;
    return {
      kind: 'image',
      url: row.url,
      alt: row.alt ?? '',
      box,
      plate: row.plate === true
    };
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
/** A number the plan states, or undefined: a field the plan omits is absent, never 0. */
function stated(value: unknown): number | undefined {
  const number = Number(value);
  return value === undefined || value === null || !Number.isFinite(number) || number <= 0
    ? undefined
    : number;
}

function linesOf(block: BodyBlock, page: PlanGrid, linePx: number): number {
  // A body picture is drawn in the text column as a 4:5 cut at a third of the measure
  // (`renderers/Blocks.svelte`). Charging it `0.66 * column_w` gave every story with a picture
  // 121px of air it never drew: A1's placement was given 675px for 350.1px of ink. Keep these two
  // in step, as `textColumns` is kept in step with the composer.
  if (block.kind === 'image') return Math.max(1, Math.round(((page.column_w / 3) * 1.25) / linePx));
  const text = block.kind === 'list' ? block.items.join(' ') : block.text;
  const perLine = Math.max(1, Math.floor(page.characters));
  return Math.max(1, Math.ceil(text.length / perLine));
}

/** A display character advances about half an em; a label character more, at tracking. */
const DISPLAY_EM = 0.5;
/** The loosest of the role leadings (`ROLES`), so a head is never charged less than it draws. */
const HEAD_LEADING = 1.2;
/** The attribution line above a body: one micro line and the margin that carries it. */
const ATTRIBUTION_PX = 18;
/** The gap a sheet keeps under every paragraph it prints (`p.mb-[10px]`, `geometry.para_gap`). */
const PARAGRAPH_GAP_PX = 10;
/**
 * The rows a section label is drawn in above the section it names.
 *
 * The reader's half of the composer's `SHARED_LABEL_ROWS` (`docs/page-contract.md` §7): a sheet
 * that holds the end of one section and the start of another names the second one in rows the
 * composer charged above its first block. This plan states its regions end to end and no rows, so
 * the sheet reserves them — otherwise the label is drawn in rows the previous section's own text
 * already occupies (`sectionLabels` in `page.ts` places it at `row - sharedLabelRows`).
 */
const SECTION_LABEL_ROWS = 2;

/**
 * The rows a placement's head costs — the title, and the attribution under it.
 *
 * The composer charges a piece's head as one step, `head_px`, which is two body rows
 * (`docs/page-contract.md` §7, `intent.opening.head_px`). The sheet prints that same number as a
 * *type size*, so a title that wraps to two lines is twice the step. Charging the body alone is
 * how a continuation's head was drawn over the opening beneath it: on page 4 of `mixed-day` the
 * first placement was given 3 rows (67.5px) and printed 142.5px of ink into the next one
 * (2026-11-11 reader review). The rows a placement is given are the rows it draws.
 */
function headRows(title: string, measurePx: number, headPx: number, rowPx: number): number {
  const attribution = ATTRIBUTION_PX / rowPx;
  if (!title) return attribution;
  const perLine = Math.max(1, Math.floor(measurePx / (headPx * DISPLAY_EM)));
  const lines = Math.max(1, Math.ceil(title.length / perLine));
  return (lines * headPx * HEAD_LEADING + ATTRIBUTION_PX) / rowPx;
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
    /** The section the last placement on *this* page printed, so a new one can name itself. */
    let printed: string | null = null;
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
      const bodyPairs: { entry: PlanRow; block: BodyBlock }[] = [];
      // The plan's own line counts are authoritative; only the estimate is rescaled by the
      // columns, and only for a body of more than one block (a single paragraph is not split
      // across a multicol; it sits in one column and its own lines are its height).
      let declared = 0;
      let estimated = 0;
      for (const entry of body) {
        const block = blockOf(
          entry,
          typeof entry.block === 'number' ? parts.get(`${owner}#${entry.block}`) : undefined
        );
        if (!block) continue;
        blocks.push(block);
        bodyPairs.push({ entry, block });
      }
      if (blocks.length === 0) continue;
      // A body set in columns fills half the height its line count states: `linesOf` counts the
      // lines of one column, and the page's own columns decide how many of them the reader sees
      // stacked (`textColumnsFor` answers with the page's grid on an intent plan). Charging the
      // sum drew page 3's second placement past the foot of the sheet.
      const columns = Math.max(1, grid.columns);
      // The one picture the reader lifts above the columns (`plateAndCuts`) draws the box the
      // plan charged, whole, in a spanning figure: its height is page pixels the sheet must
      // reserve, and it is not set into a column, so its rows are never divided by the column
      // count. The width-based fallback in `linesOf` prices a cut it never draws, and dividing
      // that price halved the rows a 484.5px plate was given (TASK-DK0360, A1: 135px charged).
      // A plate the plan states no box for keeps the legacy float and its legacy price.
      const { plate } = plateAndCuts(blocks, columns, piece.part === 1);
      const plateRows = plate?.box
        ? Math.max(1, Math.ceil(plate.box.height / linePxPerRow))
        : 0;
      for (const { entry, block } of bodyPairs) {
        if (block === plate && plateRows > 0) continue; // charged whole above, undivided
        const said = Math.round(Number(entry.part?.lines));
        if (Number.isFinite(said) && said > 0) declared += said;
        else estimated += linesOf(block, grid, linePxPerRow);
      }
      const lines = Math.max(1, declared + plateRows + (columns > 1 && blocks.length > 1
        ? Math.max(1, Math.ceil(estimated / columns))
        : estimated));
      const title = (region.blocks?.title ?? '').trim();
      // A sheet that holds the end of one section and the start of another names the second one in
      // rows above its first block. The plan states its regions end to end and no rows of their
      // own, so the sheet reserves the label's rows here; a label drawn without them printed over
      // the previous section's last paragraph (2026-11-11 review, pages 4, 5, 6 and 8).
      if (wrote > 0 && owner !== printed) row += SECTION_LABEL_ROWS;
      // A placement prints its head on its first part only (`showsTitle`), and a continuation
      // keeps the attribution, so the price is the title's rows plus the attribution's, or just
      // the attribution's when the plan states no title for this row.
      // **The head is reserved above the body, not folded into it.** `rowSpan` is
      // `head rows + picture rows + body rows + gaps`, and the head's rows are
      // `ceil(h_px / row_px)` from the plan's own `region.head.h_px` — the title, the deck and the
      // attribution, measured once by the composer. `headRows` is the fallback for a plan that
      // states no box (a stored edition): it charges the title's rows plus the attribution's.
      const statedHead = region.head && Number(region.head.h_px) > 0
        ? Math.ceil(Number(region.head.h_px) / linePxPerRow)
        : 0;
      const head = statedHead > 0
        ? statedHead
        : piece.part <= 1
          ? Math.ceil(headRows(title, grid.measure_w, perPage[label]?.headPx ?? linePxPerRow, linePxPerRow) + (title ? 1 : 0))
          : 0;
      // The paragraph gap the sheet keeps under every block is part of the rows it draws.
      const priced = lines + head + (blocks.length * PARAGRAPH_GAP_PX) / linePxPerRow;
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: grid.columns,
        // `lines` is the body's own rows as the plan states them (a continued row spends the
        // plan's number, not an estimate); `rowSpan` is the box, which also holds the head.
        rowSpan: Math.max(1, Math.ceil(priced)),
        lines: Math.max(1, lines),
        sectionKey: owner,
        blockKey: owner,
        role: page.role ?? region.role ?? null,
        headPx: perPage[label]?.headPx ?? null,
        // The head's measure, from the composer's `furniture.head_measure` (439.89 on an A4 front,
        // 657.64 on a reading page, 358 on the phone). The sheet drew 382 against a plan of 439.89
        // because nothing carried this number; it must read it, not measure its own container.
        // The head's terms as the composer states them: carried, never derived, and `undefined`
        // where the plan is silent so the sheet falls back - absent is not zero (DK0346).
        headLinePx: stated(region.head?.line_px),
        headLines: stated(region.head?.lines),
        headPxBox: stated(region.head?.h_px),
        headMeasurePx: stated(region.head?.measure_px),
        headDeckPx: stated(region.head?.deck_h_px),
        headAttributionPx: stated(region.head?.attribution_px),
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
        // The source's own deck (`blocks.deck`). Its height is already inside the composer's
        // `head.h_px`, so assigning it moves no row; leaving it unassigned is why no `.story-deck`
        // ever drew (TASK-DK0346).
        summary: (region.blocks?.deck ?? '').trim() || undefined,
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
      printed = owner;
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
      // The contents the page prints cost the rows its own text wraps to, and its head the same
      // step as any other. Three rows for nine story rows is how A13 printed 247.8px into 67.5.
      const perLine = Math.max(1, Math.floor(grid.characters));
      const bodyRows = Math.max(1, Math.ceil(said.length / perLine));
      const indexed = bodyRows + headRows('Inside this edition', grid.measure_w, perPage[label]?.headPx ?? linePxPerRow, linePxPerRow);
      const placement: Placement = {
        page: label, row, col: 0, colSpan: 1, rowSpan: Math.max(1, Math.ceil(indexed)), lines: Math.max(1, bodyRows),
        sectionKey: page.item, blockKey: `${page.item}#index`, role: 'index',
        part: 1, parts: 1, blockStart: null, blockEnd: null,
        continuesOnPage: null, continuedFromPage: null
      };
      items.push({
        sectionKey: page.item, position: items.length, type: 'article',
        title: 'Inside this edition', url: null, publishedAt: null, source: '',
        summary: said, body: [], reasons: [], placement
      });
      row += placement.rowSpan;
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
      const perLine = Math.max(1, Math.floor(grid.characters));
      const bodyRows = Math.max(1, Math.ceil(said.join(' ').length / perLine));
      const closeRows = Math.max(2, Math.ceil(bodyRows + headRows('This edition', grid.measure_w,
        perPage[label]?.headPx ?? linePxPerRow, linePxPerRow)));
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: 1,
        rowSpan: closeRows,
        lines: closeRows,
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
      row += placement.rowSpan;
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
    // No plan on disk states a date, so the dateline prints none rather than a date the paper
    // never had. A stored edition passes its own (`adapt.ts`), and that one still prints.
    localDate: '',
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
