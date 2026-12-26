import type { ReaderPagePlan } from "../curated/page-plan";
import type { Credit } from "./credits";
import type { FrameSelection } from "./frames";

/**
 * The shape the edition page renders (docs/schema.md §3.4,
 * docs/composition-engine.md).
 *
 * TEMPORARY: this is written by hand to mirror the schema. ARCHITECTURE.md §4
 * says the frontend uses a TS client generated from OpenAPI; that pipeline does
 * not exist yet. When the read endpoint and generated client land, replace this
 * file with the generated types and change only `lib/server/editions.ts`.
 *
 * Media, bylines and platform names are optional: the docs do not define their
 * payload keys yet, so the page draws them only when an item carries them.
 */

// why: closed block-style enum; an unknown style falls back to list · docs/composition-engine.md
export type SectionStyle = "lead" | "list" | "grid" | "compact";

export interface LayoutSection {
  key: string;
  title: string;
  /** 1 to 12 columns on the flow grid. */
  span: number;
  style: string;
  /** Shown when the section is empty. Without it the section collapses. */
  empty?: string;
  /** Schema-3 blocks: the modules this section is made of. */
  blocks?: LayoutBlock[];
}

// why: the closed block-style enum; an unknown style is derived · docs/drawing-vocabulary.md
export type BlockStyle = "lead" | "story" | "brief" | "rail" | "panel";

/**
 * One authored block. `style` states the role it prints at; without it the
 * composer and the page derive one from position and span, and both use the
 * same rule (`roleOf`).
 */
export interface LayoutBlock {
  key: string;
  style?: BlockStyle;
}

export interface FrozenLayout {
  schema: number;
  name: string;
  sections: LayoutSection[];
}

/**
 * `{kind, code, params}` as stored in `edition_items.reasons`.
 *
 * The reader sees them as sentences through the "Why here?" popover: `why.ts`
 * owns the copy, and `why.test.ts` fails when a documented code has none.
 */
export interface Reason {
  kind: string;
  code: string;
  params: Record<string, unknown>;
}

/**
 * Where the composer placed this item (docs/composition-engine.md §5.1). Absent
 * on editions composed before schema 3, which the reader still flows.
 */
export interface Placement {
  /** The page's head size, from the plan's row; null when the plan states none (DK0338). */
  headPx?: number | null;
  /** The head's measure, from the composer's `head.measure_px` (DK0346). */
  headMeasurePx?: number;
  /** The line box the composer charged for the head. Carried, never re-derived (DK0346). */
  headLinePx?: number;
  /** The lines the composer charged for the head. */
  headLines?: number;
  /** The head's whole box (`h_px`): line boxes, deck and attribution. */
  headPxBox?: number;
  /** The deck's height inside the head box. */
  headDeckPx?: number;
  /** The attribution's height inside the head box. */
  headAttributionPx?: number;
  /** The page as stored, e.g. "A1": the section letter and the page number. */
  page: string;
  /** A page row. 0 is the paper's top edge, so the masthead band counts. */
  row: number;
  /** 0-based column on the page grid. */
  col: number;
  colSpan: number;
  rowSpan: number;
  /** Rows of type; equal to `rowSpan` for text. */
  lines: number;
  /** The layout section the composer placed this row in. */
  sectionKey?: string | null;
  blockKey: string | null;
  role: string | null;
  part: number | null;
  parts: number | null;
  // why: inclusive range of body blocks this row prints · ADR-0010
  blockStart: number | null;
  blockEnd: number | null;
  continuesOnPage: string | null;
  continuedFromPage: string | null;
}

/**
 * The page contract's numbers, frozen on the edition by the composer
 * (docs/composition-engine.md). The renderer reads these; it keeps no copy.
 */
export interface PageContract {
  /** Rows of the paper's first page that carry the nameplate. */
  mastheadRows: number;
  /** Rows a section's own first page gives to its band. */
  sectionBandRows: number;
  /** Rows a section that starts below another one takes for its label. */
  sharedLabelRows: number;
  panelHeaderRows: number;
  panelFooterRows: number;
  entryMax: number;
  /** Reading size, in px, for each unit. */
  typePx: Record<string, number>;
  typeLadder: number[];
  /** The narrowest span that sets a story's body in two columns. */
  textColumnsMinSpan: number;
  /** The plate's width:height, frozen by the composer. Null on old editions. */
  plateAspect: [number, number] | null;
  /**
   * The brief's budget, as the composer measured it. `sourceRows` is absent on
   * editions composed before the source row existed (page-contract §4).
   */
  brief: { headlineLines: number; bodyLines: number; sourceRows?: number };
}

/** `editions.geometry`: the frozen page box, as the composer measured it. */
export interface PageGeometry {
  page: string;
  /** The head size the plan reserved for this page's furniture, px; null when it states none. */
  headPx?: number | null;
  /** Rows reserved for the nameplate on this page; 0 is a stated fact, not a default. */
  mastheadRows?: number;
  columns: number;
  gutterPx: number;
  widthPx: number;
  heightPx: number;
  contentWidthPx: number;
  contentHeightPx: number;
  /** Absent on editions composed before the page contract. */
  contract?: PageContract;
  /**
   * Each page's own box, keyed by page label, when the pages differ
   * (TASK-DK0310). An intent plan states a grid per page — a one-column front,
   * a two-column reading page — and `pageBox(edition, page)` prefers this over
   * the edition's one number. Absent on stored editions, whose pages agree.
   */
  pages?: Record<string, Omit<PageGeometry, 'page' | 'pages' | 'contract'>>;
}

/** `editions.type_spec`: the frozen type, in px. */
export interface TypeSpec {
  family: string;
  weight: number;
  sizePx: number;
  leadingPx: number;
  columnPx: number;
}

/** The grid a page is drawn on: every number here is frozen on the edition. */
export interface PageBox {
  columns: number;
  gutter_px: number;
  content_width_px: number;
  content_height_px: number;
  size_px: number;
  row_px: number;
  /** Content height divided by the leading: how many rows a page holds. */
  rows: number;
}

export interface EditionItem {
  sectionKey: string;
  position: number;
  /** `article`, `release`, `status_event`, or a plugin type (generic fallback). */
  type: string;
  title: string | null;
  url: string | null;
  /** Where the source says the full story is read. */
  openAt?: 'reader' | 'source';
  /** ISO 8601 UTC, or null when the source gave no date. */
  publishedAt: string | null;
  /** The source's own display name, from the edition's frozen source snapshot. */
  source: string;
  /** The source's stated credit, when the source plugin declares one. */
  credit?: Credit;
  /** The platform the source lives on ("Substack", "YouTube"), when known. */
  platform?: string;
  /** The creator or author, when the source gives one. */
  byline?: string;
  /** Shown only when present. The payload key is not defined in the docs yet. */
  summary?: string;
  /** The full text, as typed blocks in document order (ADR-0010). */
  body?: BodyBlock[];
  /** A line worth setting apart, drawn in a boxed pull quote. */
  pullQuote?: string;
  /** A photo or video still. Without `url` a labelled placeholder is drawn. */
  image?: ItemImage;
  /** Video length in minutes, for the `video` type. */
  durationMinutes?: number;
  reasons: Reason[];
  /** What a bounded reading unit prints: a brief's clipped text, a cut story's foot. */
  display?: ItemDisplay;
  /**
   * A sample the preview's sketch composed, not a stored story: the pane draws
   * placeholder type in the rows the composer measured (`spare.ts`' sibling,
   * `sketch`). A sample carries no body — the words were borrowed to measure.
   */
  sketch?: boolean;
  /** Where the composer put this item. Absent before schema 3 (see `Placement`). */
  placement?: Placement;
  /** Derived on read (TASK-DK0092); sample data may omit it. */
  facets?: Facets;
  /** The item version, which is what a margin mark is anchored to (ADR-0014). */
  itemVersionId?: string;
  /** The item the row shows; keeping the whole article attaches by this id. */
  itemId?: string;
}

/**
 * The composer's bounded output for one item (docs/composition-engine.md, reading
 * units). A brief stores the headline and body text it was charged for; the
 * renderer prints these strings instead of clipping the article again.
 */
export interface BriefDisplay {
  headline: string;
  text: string;
  headline_lines: number;
  body_lines: number;
  truncated: boolean;
  /** Compact pixel-charged spacing; absent on editions with legacy row charges. */
  compact?: boolean;
  /**
   * The source's name, on the charged row beneath the body
   * (docs/composition-engine.md §4). Absent on editions composed before the
   * source row existed: the renderer then draws no source line, because the
   * composer never charged its row.
   */
  source?: string;
}

/**
 * How one printed part draws its body (docs/composition-engine.md §6). The composer
 * measured these runs, so the renderer follows them instead of deciding for
 * itself which picture breaks the text.
 */
export type PageRun =
  | { kind: "text"; from: number; to: number }
  | { kind: "figure"; block: number; rows: number }
  | { kind: "inline"; block: number; rows: number };

// why: how the composer presented the block a placement belongs to · docs/composition-engine.md
export interface PresentedAs {
  /** The look that printed. */
  look?: string;
  /** The width the reader asked for, or `auto`. */
  width?: string;
  /** The columns the block printed across. */
  span?: number;
  /** The look a rule moved it off, and the rule's own name for why. */
  look_adjusted_from?: string;
  look_because?: string;
  width_because?: string;
}

export interface ItemDisplay {
	// why: a summary is a pointer, not the story's printing · ADR-0147
	summary?: boolean;
  brief?: BriefDisplay;
  /**
   * The frozen facts about the block this placement belongs to (TASK-DK0095):
   * what the composer decided, stored so a past edition still explains itself.
   */
  presented_as?: PresentedAs;
  /** True on the last part of a story the page budget cut. */
  truncated?: boolean;
  /** The drawing plan for this part's body: text runs, figures, inline pictures. */
  runs?: PageRun[];
  /** False when the item's cover is a banner or divider, not a photograph. */
  plate?: boolean;
  /**
   * The block label the composer charged in the two rows above this
   * placement, in the block's own columns (docs/composition-engine.md §7). Absent
   * on every placement but the first entry of a brief block, and on editions
   * composed before the label existed.
   */
  label?: string;
  // why: the reading unit the composer resolved for this placement · ADR-0093
  unit?: string;
  // why: the look the composer resolved and froze here · docs/drawing-vocabulary.md
  look?: string;
  /** The day header this agenda entry opens, with its row charged here (design §5.6). */
  day?: string;
  /** The block's one tile aspect, `[width, height]` (design §5.5). */
  aspect?: [number, number];
  // why: the pointer is the page the composer resolved after the solve · ADR-0147
  pointer?: string;
  /**
   * A sheet that states the edition's contents and prints no story (the index sheet).
   *
   * The plan states it (`contents.attach`) and the stored edition writes it a row
   * (`plan_rows.index_page`), so both routes draw one sheet from one shape: a head and the
   * listing, whose page numbers are the printed ones (`TASK-DK0340`).
   */
  index?: { headline: string; text: string };
}

/** The closed set of body block kinds the RSS plugin emits (ADR-0010 §1). */
/**
 * One printed piece of a block a page break split (TASK-DK0321).
 *
 * The plan states the pieces; the drawing states the same numbers on the piece it
 * prints. Nothing derives a second split from them.
 */
export interface BlockPart {
  /** 1-based: the first piece opens the block. */
  index: number;
  /** Pieces the block prints in. */
  of: number;
  /** Lines printed before the cut, from the block's start. */
  splitAfterLines: number;
  /**
   * Where the cut falls in the block's text, in UTF-16 units (a browser string
   * index), or null when the plan stated only a line count. A renderer cuts exactly
   * here, so the drawn piece and the stated piece cannot disagree.
   */
  splitOffsetUtf16: number | null;
  /** Lines this piece draws. */
  lines: number;
}

export type BodyBlock =
  | { kind: "paragraph"; text: string; part?: BlockPart }
  | { kind: "heading"; level: number; text: string }
  | {
      kind: "image";
      url: string;
      alt?: string;
      /** The source picture's own size, when the body states it (`plan_material.body`). */
      width?: number;
      height?: number;
      /** The box the plan charged for this picture, in page pixels. The sheet draws it. */
      box?: { width: number; height: number };
      /** The composer's verdict that this picture opens its story and spans the measure. */
      plate?: boolean;
    }
  | { kind: "list"; ordered: boolean; items: string[] }
  | { kind: "quote"; text: string }
  | { kind: "code"; text: string };

// why: a picture and the box it reserves, as [width, height] · docs/composition-engine.md
export interface FacetArt {
  url: string;
  aspect: [number, number];
}

/**
 * The one typed view of an item a look draws. Every string is a stored field,
 * so a look never reads a type payload and never invents text.
 */
export interface Facets {
  title: string;
  subtitle?: string;
  art?: FacetArt;
  /** ISO 8601 with an offset; the item's own time axis. */
  when?: string;
  whenKind: 'published' | 'starts' | 'airs';
  durationS?: number;
  place?: string;
  badge?: string;
  summary?: string;
}

export interface ItemImage {
  url?: string;
  alt: string;
  caption?: string;
}

/** A source that did not answer, shown in its section (design: "Source notice"). */
/**
 * A section that printed nothing in this edition. It spent no paper, so the
 * page says it was quiet: quiet and broken must not look the same.
 */
export interface QuietSection {
  key: string;
  title: string;
  /** The section's own sentence, e.g. "Nothing new since your last edition." */
  empty: string;
}

// why: a quiet section's line, at the row the composer charged · docs/composition-engine.md
export interface EditionNote {
  /** The section it stands for. */
  key: string;
  title: string;
  /** The section's own sentence, the same one the settings surface shows. */
  text: string;
  /** The page letter the note prints on. */
  page: string;
  /** The absolute grid row it was charged, so the sheet draws it and measures nothing. */
  row: number;
}

export interface SourceNotice {
  sectionKey: string;
  source: string;
  /** ISO 8601 UTC of the last successful fetch, when known. */
  lastSuccessfulAt?: string;
}

/**
 * Why items did not print (transparency, ARCHITECTURE §1). The composer stores a
 * cut row for each one, with a structured reason; these are the totals.
 */
export interface CutCounts {
  /** Fell outside the section's window, e.g. older than 7 days. */
  window: number;
  /** Already printed in an earlier edition. */
  seen: number;
  /** Every cut, including caps and duplicates. */
  total: number;
}

export interface Edition {
  /** Placement-range semantics; v3 indexes original body blocks. */
  composerVersion?: string;
  /**
   * The curated page plan, when the curated engine composed this edition (ADR-0089 §6, §7).
   * `null`/absent: the edition draws from its placements, as it always has. One field
   * decides which page source the reader draws, and it is read once.
   */
  pagePlan?: ReaderPagePlan | null;
  /**
   * Where the reader fetches that plan, when the server kept it out of the payload (ADR-0089 §7).
   * The plan is 1.36 MB; a real edition names a url and the reader reads it after it mounts.
   * A fixture may still carry `pagePlan` inline, and then there is no url.
   */
  planUrl?: string | null;
  frames?: FrameSelection;
  /** Why items did not print, when the API reported any cuts. */
  cuts?: CutCounts;
  /**
   * The rows the plan reserved for the index line (`plan.index.rows`), when the edition carries
   * the composer's plan. The sheet draws inside this span; the arithmetic in `indexLineRows` is
   * the fallback for an edition composed before the plan stated the count (`TASK-DK0351`).
   */
  planIndexRows?: number;
  /** `papers.name`, e.g. "My paper". */
  paperName: string;
  number: number;
  /** `YYYY-MM-DD` in the owner's timezone. */
  localDate: string;
  composedAt: string;
  /** IANA name from `users.timezone`; every time on the page is shown in it. */
  timezone: string;
  status: "ready" | "partial";
  layout: FrozenLayout;
  items: EditionItem[];
  /** Every source credit this edition's frozen snapshot states once (shown by default). */
  credits?: Credit[];
  /** Sources that were unavailable for this edition. */
  notices?: SourceNotice[];
  /** Sections that printed nothing, so the page can say so. */
  quietSections?: QuietSection[];
  /** Those same sections as a printed line each, where they would have stood. */
  notes?: EditionNote[];
  /** The page the edition was composed for. Absent before schema 3. */
  pageCount?: number;
  paperGeneration?: number;
  geometry?: PageGeometry;
  typeSpec?: TypeSpec;
}

export interface EditionLink {
  number: number;
  localDate: string;
}

/** What the page needs beyond the edition itself. */
export interface EditionPageData {
  slug: string;
  /**
   * `editions.id`, so the reader can record that an article was opened from this paper
   * (ADR-0096 §3c). Absent when the reader has no edition id (the Library's article view):
   * the reader then posts nothing, because there is no edition to record against.
   */
  editionId?: string;
  edition: Edition;
  previous: EditionLink | null;
  next: EditionLink | null;
  /** Every past edition, newest first, for the reader's sidebar. */
  editions: EditionLink[];
  /** True when the sidebar omits older editions. */
  hasMore: boolean;
  /** When the paper's next scheduled edition is made; null when unknown. */
  nextEdition?: NextEdition | null;
}

/** The next scheduled compose: a UTC instant and the paper's timezone. */
export interface NextEdition {
  at: string;
  timezone: string;
}
