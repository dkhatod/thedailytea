/**
 * The stored placement, read as a page (docs/composer-design.md §5.1, §11).
 *
 * Pure, no I/O: the browser draws where the composer said and computes nothing
 * about layout. Everything here is either a number frozen on the edition or a
 * lookup into it, so a page cannot disagree with the paper the server stored.
 *
 * Editions composed before schema 3 carry no placement. `placedPages` returns
 * an empty list for those and the reader falls back to the flow layout in
 * `plan.ts`, which is still the right page for them.
 */
import type {
  EditionNote,
  BodyBlock,
  BriefDisplay,
  Edition,
  EditionItem,
  FrozenLayout,
  PageBox,
  PageContract,
  Placement,
} from "./types";

/**
 * A4 at 96 dpi with 18/16/14/16 mm margins. Only used when an edition predates
 * the frozen box; every edition composed since schema 3 stores its own.
 */
const FALLBACK_BOX: PageBox = {
  columns: 12,
  gutter_px: 12,
  content_width_px: 674,
  content_height_px: 987,
  size_px: 17,
  row_px: 26,
  rows: 37,
};

/**
 * The page contract's numbers. The composer freezes them on the edition
 * (`geometry.contract`); an edition composed before the contract keeps its old
 * band, so no published page changes under the reader.
 */
const CONTRACT: PageContract = {
  mastheadRows: 6,
  sectionBandRows: 2,
  sharedLabelRows: 2,
  panelHeaderRows: 2,
  panelFooterRows: 1,
  entryMax: 24,
	  typePx: {
    lead: 38,
    story: 22,
    brief: 13,
    rail: 13,
    panel: 17,
    tile: 10,
    label: 13,
    micro: 10,
  },
  typeLadder: [38, 22, 17, 13, 10],
  textColumnsMinSpan: 7,
  plateAspect: null,
  brief: { headlineLines: 2, bodyLines: 4 },
};

/** The band the composer used before the contract existed (four rows). */
const LEGACY_BAND_ROWS = 4;

/** The row the composer charges for the index line (`INSIDE_ROWS`). */
export const INSIDE_ROWS = 1;

/** A label character at the index line's tracking, in ems; and the line it sits on (15px at 10px). */
const LABEL_EM = 1.13;
const LABEL_LINE = 1.5;

/**
 * The rows the index line needs, from the entries it prints.
 *
 * The composer charges **one** row (`INSIDE_ROWS`, `page_bounds.py`) because the line was designed
 * for a paper with two or three sections: "Inside · Front Page A1 · Art B3". A paper with nine
 * sections cannot set nine names in that row, and a grid item with a fixed row span does not grow
 * — the text wraps and paints over the row below. On `mixed-day` A1 it printed 116px of entries
 * into an 18.8px row, over the section band and the lead's own headline (2026-11-11 review).
 *
 * So the rows are counted from the entries, and the sheet is charged for what it prints. The
 * count is deliberately generous: a row the line does not use is a row the page did not spend, but
 * a row it needs and does not own is two texts in one place.
 */
export function indexLineRows(
  entries: readonly { title: string }[],
  measurePx: number,
  microPx: number,
  rowPx: number,
): number {
  if (entries.length === 0) return 0;
  const perLine = Math.max(1, Math.floor(measurePx / (microPx * LABEL_EM)));
  // "Inside" plus, per entry, its title, its letter and the separator between entries.
  const characters = 6 + entries.reduce((total, entry) => total + entry.title.length + 5, 0);
  const lines = Math.max(1, Math.ceil(characters / perLine));
  return Math.max(1, Math.ceil((lines * microPx * LABEL_LINE) / rowPx));
}

/** The contract frozen on an edition, or the pre-contract defaults. */
export function pageContract(edition: Edition): PageContract {
  const frozen = edition.geometry?.contract;
  if (frozen) return frozen;
  return { ...CONTRACT, sectionBandRows: LEGACY_BAND_ROWS };
}

/** A reading size from the frozen contract, with the ladder's default. */
export function typePx(edition: Edition, role: string): number {
  return pageContract(edition).typePx[role] ?? CONTRACT.typePx[role] ?? 17;
}

/**
 * What a brief prints: the composer's clipped headline and text, or null when
 * this item is not a brief. The renderer prints these strings as they are; it
 * does not clip again, so the page cannot disagree with what was charged.
 */
export function briefOf(item: EditionItem): BriefDisplay | null {
  return item.display?.brief ?? null;
}

/** The headline the page prints for an item (a brief's clipped one wins). */
export function headlineOf(item: EditionItem): string | null {
  return briefOf(item)?.headline ?? item.title;
}

/** The body blocks the page prints for a placed item (a brief prints its text). */
export function printedBlocks(
  item: EditionItem,
  blocks: BodyBlock[],
): BodyBlock[] {
  const brief = briefOf(item);
  if (brief) return brief.text ? [{ kind: "paragraph", text: brief.text }] : [];
  return blocks;
}

/** True on the last part of a story the page budget cut. */
export function isCut(item: EditionItem): boolean {
  return item.display?.truncated === true && briefOf(item) === null;
}

export interface PlacedItem {
  item: EditionItem;
  placement: Placement;
}

/**
 * One entry of the paper's index: a section and the letter it begins at. The
 * letter is read from the placement rows, never from the section's order.
 */
export interface InsideEntry {
  /** The section's own name, as the layout froze it. */
  title: string;
  /** The page the section starts on, e.g. "B1". */
  letter: string;
}

export interface DrawnPage {
  /** The page as stored, e.g. "A1". */
  key: string;
  /** The section the page belongs to, for the running head. */
  sectionKey: string;
  items: PlacedItem[];
  /** Rows at the top of this page reserved for the nameplate; 0 on inner pages. */
  mastheadRows: number;
  /** Rows following the nameplate reserved for the section title. */
  sectionBandRows?: number;
  /**
   * Rows under the nameplate reserved for the index line. The composer charges
   * them on A1 when the paper has more than one section (`INSIDE_ROWS`), so the
   * renderer draws the line in rows the composer already took.
   */
  insideRows?: number;
  /** The index line's entries, in reading order. Absent on a one-section paper. */
  inside?: InsideEntry[];
  /** True when this page is the first page of its section. */
  sectionStart: boolean;
}

/**
 * Reading order of a page label: letters first (A..Z, then AA..), then number.
 * A label the composer cannot have written sorts last rather than throwing.
 */
export function pageOrder(page: string): number {
  const match = /^([A-Z]+)(\d+)$/.exec(page);
  if (!match) return Number.MAX_SAFE_INTEGER;
  let letters = 0;
  for (const ch of match[1]) letters = letters * 26 + (ch.charCodeAt(0) - 64);
  return letters * 10000 + Number(match[2]);
}

/**
 * A story sets its body text in columns (docs/paper-page-design.md, ADR-0017).
 * The composer uses the same rule, so the line count it reserved is the line
 * count the browser draws: keep these two in step.
 */
export function textColumns(span: number, minSpan = 6): number {
  return span >= minSpan ? 2 : 1;
}

/**
 * The columns a story's body is set in on this edition.
 *
 * A contract edition freezes the threshold the composer measured with; an
 * edition composed before the contract keeps its old rule (composer 4 set two
 * columns from span 6, earlier composers set one), so a stored page does not
 * change under the reader.
 */
export function textColumnsFor(edition: Edition, span: number): number {
  const frozen = edition.geometry?.contract;
  if (frozen) return textColumns(span, frozen.textColumnsMinSpan);
  // An intent plan states the body's columns per page (`pages[].grid`) and the adapter copies
  // that count into the placement's `colSpan`, so the span is the answer. The reader used to fall
  // through to 1 and draw a two-column page as one wide column: the empty second column the gap
  // audit found (TASK-DK0317).
  if (edition.geometry?.pages) return Math.max(1, span);
  return edition.composerVersion === "4" ? textColumns(span) : 1;
}

/**
 * The head runs at the size the plan reserved for it (`head_px`), and at the body's own row height
 * when the plan states none: an invented 38px was the reader deciding what the plan had not.
 */
export function headSizeOf(placement: { headPx?: number | null } | undefined, fallbackPx: number): number {
  return placement?.headPx ?? fallbackPx;
}

/**
 * The box one page draws in: its own grid when the plan states one, the edition's otherwise.
 *
 * `pageBox(edition)` answers for the edition. A plan sets a grid per page role - a one-column
 * front, a two-column reading page - so every sheet asks for the page it is drawing, and no
 * component has to know which page it is (TASK-DK0317).
 */
export function pageGrid(edition: Edition, page: string): PageBox {
  return pageBox(edition, page) ?? FALLBACK_BOX;
}

/**
 * The type a block prints at (docs/paper-page-design.md, rule 2). The composer
 * measures the same roles at the same sizes, so a headline's rows are the rows
 * it costs: keep the two in step.
 */
export type Role = "lead" | "story" | "brief" | "rail" | "panel";

// `titlePx` is retired: every head draws the plan's `head_px` (`DK0338`). The table keeps the
// leading and the plate's aspect, which the plan does not state yet, and a `titlePx` per role is
// still read as a *last* resort so an edition composed before `head_px` can draw at all.
export const ROLES: Record<
  Role,
  { titlePx: number; titleLeading: number; plateAspect: string }
> = {
  lead: { titlePx: 38, titleLeading: 1.04, plateAspect: "aspect-[21/9]" },
  story: { titlePx: 22, titleLeading: 1.12, plateAspect: "aspect-video" },
  brief: { titlePx: 13, titleLeading: 1.2, plateAspect: "aspect-video" },
  rail: { titlePx: 13, titleLeading: 1.2, plateAspect: "aspect-video" },
  panel: { titlePx: 17, titleLeading: 1.2, plateAspect: "aspect-video" },
};

/**
 * The plate's CSS aspect-ratio, frozen on the edition by the composer. Null on
 * a pre-contract edition, which keeps the old 21:9 / 16:9 rendering.
 */
export function plateAspectFor(edition: Edition): string | null {
  const aspect = edition.geometry?.contract?.plateAspect;
  if (!aspect) return null;
  return `${aspect[0]} / ${aspect[1]}`;
}

const BLOCK_STYLES = new Set<Role>(["lead", "story", "brief", "rail", "panel"]);

/** At or below this span an unauthored block is a brief. Matches `RAIL_SPAN`. */
const RAIL_SPAN = 4;

/**
 * The role an item prints at. An authored block style wins; a section authored
 * as `lead` (schema 1) puts its opening item forward; otherwise the paper's
 * opening block is the lead and a narrow block is a brief. The composer derives
 * the same answer (`role_of`), so the two never disagree about a headline's size.
 */
export function roleOf(edition: Edition, item: EditionItem): Role {
  const placement = item.placement;
  if (!placement) return "story";
  // A placement stores its section; a sample or an older row may only carry
  // the item's own `sectionKey`, which is the same fact.
  const sectionKey = placement.sectionKey ?? item.sectionKey;
  const authored = blockStyle(edition, sectionKey, placement.blockKey);
  if (authored) return authored;
  const section = edition.layout?.sections.find(
    (entry) => entry.key === sectionKey,
  );
  const first = edition.layout?.sections[0];
  const opensPaper =
    section?.style === "lead" ||
    (first !== undefined &&
      first.key === sectionKey &&
      (first.blocks?.[0]?.key ?? first.key) === placement.blockKey);
  if (!opensPaper) return placement.colSpan <= RAIL_SPAN ? "brief" : "story";
  // Only the item that opens the block is the lead; its siblings are stories.
  const block = edition.items.filter(
    (entry) =>
      (entry.placement?.sectionKey ?? entry.sectionKey) === sectionKey &&
      entry.placement?.blockKey === placement.blockKey,
  );
  return item.position === Math.min(...block.map((entry) => entry.position))
    ? "lead"
    : "story";
}

/** The authored style of the block a placement belongs to, when the page knows it. */
export function blockStyle(
  edition: Edition,
  sectionKey: string | null | undefined,
  blockKey: string | null | undefined,
): Role | null {
  const section = edition.layout?.sections.find(
    (entry) => entry.key === sectionKey,
  );
  const block = section?.blocks?.find((entry) => entry.key === blockKey);
  const style = block?.style;
  return style !== undefined && BLOCK_STYLES.has(style) ? style : null;
}

/** Rows the composer reserves above a panel's first tile for its header. */
export const PANEL_HEADER_ROWS = CONTRACT.panelHeaderRows;

/** A media panel on a page: one block, drawn as one unit (ADR-0017). */
export interface PanelGroup {
  blockKey: string;
  /** `video` or `audio`, from the items the block holds. */
  media: string;
  label: string;
  items: PlacedItem[];
  /** The grid cell the header occupies. */
  headerRow: number;
  footerRow: number;
  col: number;
  colSpan: number;
}

function mediaOf(item: EditionItem): string | null {
  if (item.type === "video" || item.type === "audio") return item.type;
  const body = item.body ?? [];
  if (body.some((block) => block.kind === "image")) return "video";
  return null;
}

const PANEL_LABELS: Record<string, string> = {
  video: "Watch",
  audio: "Listen",
};

/** The panels on a page, each with the rows reserved for its furniture. */
export function panelGroups(
  page: DrawnPage,
  contract: PageContract = CONTRACT,
): PanelGroup[] {
  const groups = new Map<string, PlacedItem[]>();
  for (const placed of page.items) {
    if (placed.placement.role !== "tile") continue;
    const key = placed.placement.blockKey ?? "panel";
    const list = groups.get(key);
    if (list) list.push(placed);
    else groups.set(key, [placed]);
  }
  return [...groups].map(([blockKey, items]) => {
    const media = mediaOf(items[0].item) ?? "video";
    const first = Math.min(...items.map((placed) => placed.placement.row));
    const last = Math.max(
      ...items.map((placed) => placed.placement.row + placed.placement.rowSpan),
    );
    return {
      blockKey,
      media,
      label: PANEL_LABELS[media] ?? "Watch",
      items,
      headerRow: Math.max(0, first - contract.panelHeaderRows),
      footerRow: last,
      col: Math.min(...items.map((placed) => placed.placement.col)),
      colSpan: Math.max(...items.map((placed) => placed.placement.colSpan)),
    };
  });
}

/**
 * The first picture in a multi-column story is the lead plate: it spans the
 * story's columns and prints above them. Every later picture is a cut floated
 * inside one column, where the text wraps beside it.
 */
export function plateAndCuts(
  blocks: BodyBlock[],
  columns: number,
  /** Only the story's own opening part owns the plate; later parts print cuts. */
  lift = true,
): { plate: (BodyBlock & { kind: "image" }) | null; rest: BodyBlock[] } {
  if (!lift) return { plate: null, rest: blocks };
  // The plan states which picture is the plate (`plate: true`), and a front's lead picture is one
  // on a grid of a single column. A rule about columns is not a statement about the plan.
  const stated = blocks.findIndex((block) => block.kind === "image" && block.plate === true);
  const index = stated >= 0 ? stated : columns < 2 ? -1 : blocks.findIndex((block) => block.kind === "image");
  if (index < 0) return { plate: null, rest: blocks };
  return {
    plate: blocks[index] as BodyBlock & { kind: "image" },
    rest: [...blocks.slice(0, index), ...blocks.slice(index + 1)],
  };
}

/** The pages of a placed edition, in reading order. Empty when unplaced. */
export function placedPages(edition: Edition): DrawnPage[] {
  const byPage = new Map<string, PlacedItem[]>();
  for (const item of edition.items) {
    const placement = item.placement;
    if (!placement || !placement.page) continue;
    const list = byPage.get(placement.page);
    if (list) list.push({ item, placement });
    else byPage.set(placement.page, [{ item, placement }]);
  }
  // A page the plan states is a drawn page, even with no placement on it: the close page carries
  // counts, the held list and the doors, and none of them is a region. Without this the reader
  // drew 12 sheets for a 13-page plan and the edition had no ending (TASK-DK0342).
  for (const label of Object.keys(edition.geometry?.pages ?? {})) {
    if (!byPage.has(label)) byPage.set(label, []);
  }
  if (byPage.size === 0) return [];

  const keys = [...byPage.keys()].sort((a, b) => pageOrder(a) - pageOrder(b));
  const contract = pageContract(edition);
  const microPx = typePx(edition, 'micro');
  const titles = new Map(
    (edition.layout?.sections ?? []).map((section) => [section.key, section.title]),
  );
  // Where each section begins, in reading order. A section that printed nothing
  // is not in `byPage`, so it is not in the index: a map to nowhere is worse
  // than a shorter map (ADR-0047).
  // A section begins where its first item prints, which is not always the
  // first item of the page: two sections can share a sheet (ADR-0018).
  const starts = new Map<string, string>();
  for (const key of keys) {
    for (const { item } of byPage.get(key) ?? []) {
      if (!starts.has(item.sectionKey)) starts.set(item.sectionKey, key);
    }
  }
  const inside: InsideEntry[] =
    starts.size > 1
      ? [...starts].map(([sectionKey, letter]) => ({
          title: titles.get(sectionKey) ?? sectionKey,
          letter,
        }))
      : [];
  let previousSection = "";
  return keys.map((key, index) => {
    // `key` came from this map, so the list exists; ?? [] says so without an
    // assertion that would break if the lookup ever changed.
    const items = (byPage.get(key) ?? []).sort(
      (a, b) =>
        a.placement.row - b.placement.row || a.placement.col - b.placement.col,
    );
    const sectionKey = items[0]?.item.sectionKey ?? "";
    const sectionStart = index === 0 || sectionKey !== previousSection;
    previousSection = sectionKey;
    // Everything above the first block on a page is furniture the composer
    // reserved: the nameplate on the paper's first page, the section band on
    // every section's first page. The renderer reads the height from the
    // placement and the split from the frozen contract, never from a copy of
    // the constants, so the two cannot drift.
    const headRows = sectionStart
      ? Math.max(0, items[0]?.placement.row ?? 0)
      : 0;
    // The plan states the rows its nameplate band takes (`masthead_rows`: 8 on a front, 0 on a
    // reading page). A legacy edition states none and keeps the frozen contract's 6. Taking the
    // minimum with that constant drew 6 rows of the 8 the composer charged and lost 45px of
    // furniture the page had already paid for (2026-11-11 review, image-and-masthead-evidence §5).
    // An opt-in per-page plan can state `0` to mean the first page carries no nameplate rows.
    // `??` honors that explicit zero; `||` would treat it as absent and fall back to the contract.
    // Absent still keeps the legacy fallback, and a positive value is unchanged (TASK-DK0360).
    const statedMastheadRows =
      edition.geometry?.pages?.[key]?.mastheadRows ?? contract.mastheadRows;
    const mastheadRows =
      index === 0 ? Math.min(statedMastheadRows, headRows) : 0;
    // The index line sits between the nameplate and the section band on A1. It
    // draws only when the paper has more than one section to name, and it takes
    // the rows its own entries need — not the one row the composer charged for a
    // two-section paper. A fixed row span cannot grow: the entries wrap and paint
    // over the band and the lead's headline below (2026-11-11 review).
    const box = pageGrid(edition, key);
    // The **plan** states the rows its index line needs (`index.rows`), and this sheet draws inside
    // that span: one author, so a fixed grid item cannot paint over the band by wanting more room
    // than it was charged. `indexLineRows` is the fallback for a plan written before the count was
    // stated — the arithmetic that was the only answer until then (TASK-DK0351).
    const stated = edition.planIndexRows;
    const insideWanted =
      index === 0 && inside.length > 0 && headRows >= mastheadRows + INSIDE_ROWS
        ? typeof stated === 'number'
          ? stated
          : indexLineRows(inside, box.content_width_px, microPx, box.row_px)
        : 0;
    const insideRows = insideWanted > 0 ? Math.max(INSIDE_ROWS, insideWanted) : 0;
    // The nameplate already names the paper, so the composer charges no band on
    // it (page-contract §7). Any rows between the furniture and the first block
    // are the block's own header, and drawing a band over them printed two
    // labels on one row. Editions composed before the frozen contract did
    // charge a band there, and they keep the band they paid for.
    const banded = mastheadRows === 0 || !edition.geometry?.contract;
    const sectionBandRows = sectionStart && banded
      ? Math.max(0, headRows - mastheadRows - insideRows)
      : 0;
    // A row the line needs and does not own is a row some other text is already in, so the
    // blocks below move down by exactly the furniture the page did not charge for. Nothing is
    // clipped and nothing shrinks: the sheet draws the rows it says it draws.
    const shortfall = Math.max(0, mastheadRows + insideRows + sectionBandRows - headRows);
    const placed = shortfall === 0
      ? items
      : items.map(({ item, placement }) => ({
          item,
          placement: { ...placement, row: placement.row + shortfall },
        }));
    return {
      key,
      sectionKey,
      items: placed,
      mastheadRows,
      sectionBandRows,
      ...(insideRows > 0 ? { insideRows, inside } : {}),
      sectionStart,
    };
  });
}

/**
 * The grid to draw on, from the edition's frozen geometry and type spec.
 * Null when the edition has no placement, which is the caller's signal to use
 * the flow layout instead.
 */
export function pageBox(edition: Edition, page?: string): PageBox | null {
  if (!edition.items.some((item) => item.placement)) return null;
  // A page's own grid wins when the edition states one (TASK-DK0310): an intent plan sets a
  // one-column front and a two-column reading page, so the edition's single number would draw
  // every page as the same paper. The reader asks for the page it is drawing, not the edition.
  const own = page ? edition.geometry?.pages?.[page] : undefined;
  const geometry = own ? { ...edition.geometry, ...own } : edition.geometry;
  const spec = edition.typeSpec;
  const rowPx =
    spec?.leadingPx && spec.leadingPx > 0
      ? spec.leadingPx
      : FALLBACK_BOX.row_px;
  const contentHeightPx =
    geometry?.contentHeightPx ?? FALLBACK_BOX.content_height_px;
  return {
    columns: geometry?.columns || FALLBACK_BOX.columns,
    gutter_px: geometry?.gutterPx ?? FALLBACK_BOX.gutter_px,
    content_width_px: geometry?.contentWidthPx ?? FALLBACK_BOX.content_width_px,
    content_height_px: contentHeightPx,
    size_px: spec?.sizePx ?? FALLBACK_BOX.size_px,
    row_px: rowPx,
    rows: Math.floor(contentHeightPx / rowPx),
  };
}

/**
 * The sheet's inline grid, from the page's own box when the edition states one (TASK-DK0310).
 *
 * An intent plan sets a one-column front and a two-column reading page, so the edition's single
 * grid would draw every page as the same paper. `fallback` is what the caller already resolved
 * from the edition's box; an edition whose pages agree — every stored one — answers with it.
 */
export function sheetGridStyle(
  edition: Edition,
  page: string,
  fallback: { columns: number; gutter_px: number; rows: number; row_px: number },
  size?: { width: number; height: number }
): string {
  const box = pageBox(edition, page) ?? fallback;
  // The page's own margins: the sheet is inset by what its box leaves over, not by the edition's
  // first page. A front reads at a 465px measure and a reading page at 657.64; inset by the front's
  // margin, every inner sheet drew 465px wide, its two columns 220px, and its text overflowed
  // (TASK-DK0317: p3 +70.3, p5 +28.6, p10 +95.8).
  const own = edition.geometry?.pages?.[page];
  const margin =
    own && size
      ? `; --page-margin-x: ${Math.max(24, (size.width - own.contentWidthPx) / 2)}px; --page-margin-y: ${Math.max(24, (size.height - own.contentHeightPx) / 2)}px`
      : '';
  return `grid-template-columns: repeat(${box.columns}, minmax(0, 1fr)); grid-template-rows: repeat(${box.rows}, ${box.row_px}px); column-gap: ${box.gutter_px}px${margin}`;
}

/** A department label on a sheet that holds the end of one section and the start of another. */
export interface SectionLabel {
  row: number;
  col: number;
  colSpan: number;
  title: string;
}

/**
 * The labels a sheet needs when it carries more than one section (ADR-0018).
 *
 * The composer starts a section below the previous one when a page ends short;
 * the reader has to see the department change, so every section after the first
 * one on a sheet gets a label in the rows the composer reserved for it.
 */
/**
 * The quiet sections' lines that print on this sheet, in row order.
 *
 * The composer charges one row for a section that printed nothing and stores
 * where (ADR-0047). The sheet draws each note at that row and measures nothing,
 * so a past edition reads exactly as it printed.
 */
export function quietNotes(page: DrawnPage, edition: Edition): EditionNote[] {
  return (edition.notes ?? [])
    .filter((note) => note.page === page.key)
    .sort((a, b) => a.row - b.row);
}

export function sectionLabels(
  page: DrawnPage,
  layout?: FrozenLayout,
  contract: PageContract = CONTRACT,
): SectionLabel[] {
  const labels: SectionLabel[] = [];
  const first = page.items[0]?.item.sectionKey;
  const seen = new Set<string>();
  for (const { item, placement } of page.items) {
    if (seen.has(item.sectionKey)) continue;
    seen.add(item.sectionKey);
    if (item.sectionKey === first) continue;
    const section = layout?.sections.find(
      (entry) => entry.key === item.sectionKey,
    );
    labels.push({
      row: Math.max(0, placement.row - contract.sharedLabelRows),
      col: placement.col,
      colSpan: placement.colSpan,
      title: section?.title ?? item.sectionKey,
    });
  }
  return labels;
}

/**
 * The block labels a sheet needs, where the composer charged one: above the
 * first entry of a brief block, in the block's own columns
 * (docs/page-contract.md §7). The stored `display.label` is the draw signal —
 * editions composed before the label has none, and the sheet stays as it was.
 */
export function blockLabels(
  page: DrawnPage,
  contract: PageContract = CONTRACT,
): SectionLabel[] {
  const labels: SectionLabel[] = [];
  for (const { item, placement } of page.items) {
    const title = item.display?.label;
    if (!title) continue;
    labels.push({
      row: Math.max(0, placement.row - contract.sharedLabelRows),
      col: placement.col,
      colSpan: placement.colSpan,
      title,
    });
  }
  return labels;
}

/**
 * One column of the page grid. The composer's `span_px` is
 * `(width + gutter) * span / columns - gutter`; equal CSS columns with that
 * gutter give exactly the same width, which is why the line counts the server
 * measured still hold in the browser.
 */
export function columnPx(box: PageBox): number {
  return (
    (box.content_width_px - (box.columns - 1) * box.gutter_px) / box.columns
  );
}

/**
 * The item's cell on the page grid. CSS grid lines are 1-based, the stored
 * coordinates are 0-based.
 */
export function gridStyle(placement: Placement): string {
  return `grid-row: ${placement.row + 1} / span ${placement.rowSpan}; grid-column: ${
    placement.col + 1
  } / span ${placement.colSpan}`;
}

/**
 * The body blocks this row prints. A row with no stored range prints the whole
 * body: only a split carries a range (ADR-0013 §11). A range that runs past the
 * body prints nothing rather than the wrong paragraphs.
 */
export function partBlocks(item: EditionItem): BodyBlock[] {
  const body = item.body ?? [];
  const start = item.placement?.blockStart;
  if (start === null || start === undefined) return body;
  if (start >= body.length) return [];
  const end = item.placement?.blockEnd;
  return body.slice(
    start,
    end === null || end === undefined ? undefined : end + 1,
  );
}

/** The body blocks one measured run covers, by absolute body index. */
export function runBlocks(
  item: EditionItem,
  from: number,
  to: number,
): BodyBlock[] {
  return (item.body ?? []).slice(from, to + 1);
}

/** The title prints once, with the first part; a continuation does not repeat it. */
export function showsTitle(item: EditionItem): boolean {
  const part = item.placement?.part;
  return part === null || part === undefined || part <= 1;
}

/**
 * The head this placement prints, or `''` when it prints none.
 *
 * `showsTitle` answers "may this part print a head" — a continuation may not — and this asks the
 * second question, "does it have one". The fallback word `Untitled` said the paper had lost a story
 * when all it had was a row that continues one. The row keeps its attribution, and the running head
 * in the margin names the paper (2026-11-11 review).
 */
export function headOf(item: EditionItem): string {
  return showsTitle(item) ? (headlineOf(item) ?? '').trim() : '';
}

/** The jump line, from the stored pointer, so it cannot disagree with the page. */
export function jumpLine(item: EditionItem): string | null {
  const continues = item.placement?.continuesOnPage;
  if (continues)
    return briefOf(item)
      ? `Full story on page ${continues}`
      : `Continued on page ${continues}`;
  const cameFrom = item.placement?.continuedFromPage;
  if (cameFrom) return `Continued from page ${cameFrom}`;
  return null;
}
