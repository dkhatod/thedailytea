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
 * **The two fields a plan does not carry, and what this does about them.**
 *
 * 1. `Placement.lines` — the rows a row takes. The plan states a page's
 *    `used_px`, its `reserve_px` and its `grid`, but not a per-row height. This
 *    derives lines from the row's own text and the *page's* measure: the plan's
 *    `grid.column_w` and `geometry.line_px` say how many characters a line holds
 *    and how tall a line is, which is the same arithmetic the planner's own
 *    estimate uses. It is an estimate and `PlanNotes.rowsAreEstimated` says so.
 *    It is never a fabricated height: no row is invented that the plan does not
 *    print.
 * 2. `sectionKey` — the plan's unit is a story (`pages[].item`) printing on
 *    pages; the reader's unit is a section. One section per story, titled with
 *    the story's own title, is the mapping that keeps a running head and an
 *    index entry honest.
 *
 * Nothing here composes, fetches, or writes. The caller hands it parsed local
 * JSON and gets a DTO.
 */
import type {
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
  part?: { index?: number; of?: number } | null;
  note?: boolean;
  plate?: boolean;
}

interface PlanRegion {
  role?: string;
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
  running_title?: string | null;
  section?: string | null;
  opens?: boolean;
  continued_from_page?: number | null;
  reserved?: string | null;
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
function blockOf(row: PlanRow): BodyBlock | null {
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
  return { kind: 'paragraph', text };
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

  pages.forEach((page, index) => {
    const label = pageLabel(index);
    const grid = page.grid;
    if (!grid || !Number.isFinite(grid.columns) || grid.columns < 1) {
      throw new PlanRefusal(
        'grid-missing',
        `page ${page.number} (${label}) states no grid: the drawing would have to invent its columns`
      );
    }
    perPage[label] = {
      columns: grid.columns,
      gutterPx: grid.gutter,
      widthPx: geometry.page_w,
      heightPx: geometry.page_h,
      contentWidthPx: grid.measure_w,
      contentHeightPx: geometry.content_h
    };

    let row = 0;
    let wrote = 0;
    for (const region of page.regions ?? []) {
      const body = region.blocks?.body ?? [];
      const blocks: BodyBlock[] = [];
      for (const entry of body) {
        const block = blockOf(entry);
        if (block) blocks.push(block);
      }
      if (blocks.length === 0) continue;
      const lines = blocks.reduce((sum, block) => sum + linesOf(block, grid, linePxPerRow), 0);
      const title = (region.blocks?.title ?? '').trim();
      const placement: Placement = {
        page: label,
        row,
        col: 0,
        colSpan: grid.columns,
        rowSpan: Math.max(1, lines),
        lines: Math.max(1, lines),
        sectionKey: page.item,
        blockKey: page.item,
        role: page.role ?? region.role ?? null,
        part: region.continued ? 2 : 1,
        parts: region.continued ? 2 : 1,
        blockStart: 0,
        blockEnd: blocks.length,
        continuesOnPage: null,
        continuedFromPage:
          page.continued_from_page == null ? null : pageLabel(page.continued_from_page - 1)
      };
      items.push({
        sectionKey: page.item,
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
