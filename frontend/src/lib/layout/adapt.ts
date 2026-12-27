/**
 * Maps what the API returns onto what the page renders. Pure, so the odd cases
 * (a missing alias, a malformed layout) are unit-tested.
 *
 * The detail endpoint carries only title, URL and reasons per item. Everything
 * else the Reader draws (platform, byline, summary, body, image, type) is
 * optional on `EditionItem` and simply absent until the API supplies it.
 */
import type { components } from "../api/generated/client";

type Schemas = components["schemas"];
type EditionDetailResponse = Schemas["EditionDetailResponse"];
type EditionItemEntry = Schemas["EditionItemEntry"];
type EditionSummary = Schemas["EditionSummary"];
import type {
  BlockStyle,
  BodyBlock,
  PageRun,
  CutCounts,
  Edition,
  EditionItem,
  EditionLink,
  FacetArt,
  Facets,
  FrozenLayout,
  ItemDisplay,
  ItemImage,
  LayoutBlock,
  EditionNote,
  LayoutSection,
  PageContract,
  PageGeometry,
  Placement,
  PresentedAs,
  QuietSection,
  Reason,
  TypeSpec,
} from "./types";
import { frameSelectionFrom } from "./frames";
import { creditsFromFrozenSources, itemCreditFrom } from "./credits";

export const DEFAULT_PAPER_NAME = "My paper";
export const DEFAULT_TIMEZONE = "UTC";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

type LegacyStoredField =
  | "page" | "row" | "col" | "col_span" | "row_span" | "lines"
  | "block_key" | "role" | "part" | "parts" | "block_start" | "block_end"
  | "continues_on_page" | "continued_from_page" | "display" | "sketch" | "facets";

// why: stored-edition fields the generated detail schema omits are read as unknown · docs/data-model.md §5
function legacyField(entry: EditionItemEntry, key: LegacyStoredField): unknown {
  return (entry as unknown as Partial<Record<LegacyStoredField, unknown>>)[key];
}

/** The authored blocks of a section: only a key and a known style survive. */
const BLOCK_STYLES = new Set(["lead", "story", "brief", "rail", "panel"]);

function blocksOf(raw: unknown): LayoutBlock[] | undefined {
  if (!Array.isArray(raw)) return undefined;
  const blocks: LayoutBlock[] = [];
  for (const entry of raw) {
    if (!isRecord(entry) || typeof entry.key !== "string" || entry.key === "")
      continue;
    const style =
      typeof entry.style === "string" && BLOCK_STYLES.has(entry.style)
        ? (entry.style as BlockStyle)
        : undefined;
    blocks.push({ key: entry.key, style });
  }
  return blocks.length > 0 ? blocks : undefined;
}

/** `frozen_layout` is user-authored JSON; take only what is well-formed. */
export function layoutFrom(frozen: Record<string, unknown>): FrozenLayout {
  const rawSections = Array.isArray(frozen.sections) ? frozen.sections : [];
  const sections: LayoutSection[] = [];
  for (const raw of rawSections) {
    if (!isRecord(raw) || typeof raw.key !== "string" || raw.key === "")
      continue;
    sections.push({
      key: raw.key,
      title:
        typeof raw.title === "string" && raw.title !== "" ? raw.title : raw.key,
      span: typeof raw.span === "number" ? raw.span : 12,
      style: typeof raw.style === "string" ? raw.style : "list",
      empty: typeof raw.empty === "string" ? raw.empty : undefined,
      blocks: blocksOf(raw.blocks),
    });
  }
  return {
    schema: typeof frozen.schema === "number" ? frozen.schema : 1,
    name: typeof frozen.name === "string" ? frozen.name : "",
    sections,
  };
}

function reasonsFrom(raw: Record<string, unknown>[]): Reason[] {
  return raw.map((r) => ({
    kind: typeof r.kind === "string" ? r.kind : "",
    code: typeof r.code === "string" ? r.code : "",
    params: isRecord(r.params) ? r.params : {},
  }));
}

/**
 * The source's display name. The compose service records which source matched
 * as `matched_feed {alias}`, and `frozen_sources[alias].name` holds its name.
 */
export function sourceNameFor(
  reasons: Reason[],
  frozenSources: Record<string, unknown>,
): string {
  const matched = reasons.find((r) => r.code === "matched_feed");
  const alias = matched?.params.alias;
  if (typeof alias !== "string") return "";
  const source = frozenSources[alias];
  if (isRecord(source) && typeof source.name === "string") return source.name;
  return alias;
}

/** `YYYY-MM-DD` of an instant in a timezone (the owner's local date). */
export function localDateOf(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone }).format(new Date(iso));
}

export interface AdaptOptions {
  paperName?: string;
  timezone?: string;
  creditDisplay?: 'show' | 'hide';
  creditPlacement?: 'all' | 'footer';
}

function text(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

/**
 * Body blocks arrive as JSON from a plugin, so each one is checked. A block
 * of an unknown kind, or one missing its text, is dropped rather than failing
 * the page (ADR-0010 §1: the set is closed).
 */
export function blocksFrom(raw: unknown): BodyBlock[] | undefined {
  if (!Array.isArray(raw)) return undefined;
  const blocks: BodyBlock[] = [];
  for (const entry of raw) {
    if (!isRecord(entry)) continue;
    const body = text(entry.text);
    switch (entry.kind) {
      case "paragraph":
      case "quote":
      case "code":
        if (body) blocks.push({ kind: entry.kind, text: body });
        break;
      case "heading": {
        const level =
          typeof entry.level === "number" ? Math.round(entry.level) : 2;
        if (body)
          blocks.push({
            kind: "heading",
            level: Math.min(6, Math.max(1, level)),
            text: body,
          });
        break;
      }
      case "image": {
        const url = text(entry.url);
        if (url)
          blocks.push({
            kind: "image",
            url,
            alt: text(entry.alt) ?? undefined,
            width: numberOf(entry.width),
            height: numberOf(entry.height),
          });
        break;
      }
      case "list": {
        const items = Array.isArray(entry.items)
          ? entry.items
              .map(text)
              .filter((item): item is string => item !== null)
          : [];
        if (items.length > 0)
          blocks.push({ kind: "list", ordered: entry.ordered === true, items });
        break;
      }
      default:
        break;
    }
  }
  return blocks.length > 0 ? blocks : undefined;
}

/** `payload.image` is `{url, alt?}`; the page also wants alt text for a placeholder. */
export function imageFrom(
  raw: unknown,
  title: string | null,
): ItemImage | undefined {
  if (!isRecord(raw)) return undefined;
  const url = text(raw.url);
  if (!url) return undefined;
  return { url, alt: text(raw.alt) ?? title ?? "Photograph" };
}

function facetArt(raw: unknown): FacetArt | undefined {
  if (!isRecord(raw)) return undefined;
  const url = text(raw.url);
  if (!url) return undefined;
  const aspect = Array.isArray(raw.aspect) ? raw.aspect : [];
  const [wide, tall] = aspect.map((one) => (typeof one === "number" ? one : 0));
  return { url, aspect: wide && tall ? [wide, tall] : [16, 9] };
}

/** `facets` as the API sends them, or undefined on an older read. */
export function facetsFrom(raw: unknown): Facets | undefined {
  if (!isRecord(raw)) return undefined;
  const whenKind = text(raw.when_kind);
  return {
    title: text(raw.title) ?? "",
    subtitle: text(raw.subtitle) ?? undefined,
    art: facetArt(raw.art),
    when: text(raw.when) ?? undefined,
    whenKind: whenKind === "starts" || whenKind === "airs" ? whenKind : "published",
    durationS: typeof raw.duration_s === "number" ? raw.duration_s : undefined,
    place: text(raw.place) ?? undefined,
    badge: text(raw.badge) ?? undefined,
    summary: text(raw.summary) ?? undefined,
  };
}

/** The raw `display` record, before `displayFrom` narrows it. */
function displayOf(entry: EditionItemEntry): Record<string, unknown> {
  const display = legacyField(entry, "display");
  return isRecord(display) ? display : {};
}

export function toEdition(
  detail: EditionDetailResponse,
  options: AdaptOptions = {},
): Edition {
  const timezone = options.timezone ?? DEFAULT_TIMEZONE;
  const frozenSources = isRecord(detail.frozen_sources) ? detail.frozen_sources : {};
  const allCredits = creditsFromFrozenSources(frozenSources);
  const creditDisplay = options.creditDisplay ?? 'show';
  const creditPlacement = options.creditPlacement ?? 'all';
  const credits = creditDisplay === 'hide' ? [] : allCredits;
  const showItemCredit = creditDisplay !== 'hide' && creditPlacement === 'all';
  const items: EditionItem[] = detail.items.map((entry) => {
    const reasons = reasonsFrom(entry.reasons);
    const credit = showItemCredit ? itemCreditFrom(frozenSources, reasons) : null;
    return {
      sectionKey: entry.section_key,
      position: entry.position,
      // An older API omits the type; the article renderer is the fallback.
      type: text(entry.type) ?? "article",
      title: entry.title ?? null,
      url: entry.url ?? null,
      openAt: entry.open_at === 'source' ? 'source' : 'reader',
      publishedAt: text(entry.published_at),
      // The API names the source; fall back to resolving it from the snapshot.
      source:
        text(entry.source) ?? sourceNameFor(reasons, detail.frozen_sources),
      byline: text(entry.author) ?? undefined,
      summary: text(entry.summary) ?? undefined,
      body: blocksFrom(entry.body),
      image: imageFrom(entry.image, entry.title ?? null),
      reasons,
      ...(credit ? { credit } : {}),
      // why: a frozen facet record wins, so a past edition prints as composed · ADR-0093
      facets: facetsFrom(displayOf(entry).facets) ?? facetsFrom(legacyField(entry, "facets")),
      itemVersionId: text(entry.item_version_id) ?? undefined,
      itemId: text(entry.item_id) ?? undefined,
      display: displayFrom(displayOf(entry)),
      sketch: legacyField(entry, "sketch") === true,
      placement: placementFrom(entry),
    };
  });
  return {
    paperName: options.paperName ?? DEFAULT_PAPER_NAME,
    number: detail.number,
    // why: reader date stays derived from composed_at in the paper zone until the stored local_date migration · docs/data-model.md §5
    localDate: localDateOf(detail.composed_at, timezone),
    composedAt: detail.composed_at,
    timezone,
    status: detail.status === "partial" ? "partial" : "ready",
    layout: layoutFrom(detail.frozen_layout),
    frames: frameSelectionFrom(detail.frozen_layout) ?? undefined,
    items,
    ...(credits.length > 0 || (creditDisplay === 'hide' && allCredits.length > 0)
      ? { credits }
      : {}),
    quietSections: quietFrom(detail),
    notes: notesFrom(detail),
    pageCount: detail.page_count ?? undefined,
    // The plan's own count, when the API sends one. Absent (or null) on an edition composed
    // before the plan stated it: the sheet then counts the rows itself (`indexLineRows`).
    planIndexRows: numberOf(detail.plan_index_rows),
    paperGeneration: numberOf(detail.paper_generation),
    composerVersion: text(detail.composer_version) ?? undefined,
    cuts: cutsFrom(detail),
    geometry: geometryFrom(detail.geometry),
    typeSpec: typeSpecFrom(detail.type_spec),
  };
}

/** One newest-first summary as a reader link (number plus local date). */
export function editionLink(
  summary: EditionSummary,
  timeZone: string = DEFAULT_TIMEZONE,
): EditionLink {
  return {
    number: summary.number,
    // why: edition links keep the timezone-derived date from composed_at instead of summary.local_date · docs/data-model.md §5
    localDate: localDateOf(summary.composed_at, timeZone),
  };
}

/** The nearest older and newer editions in a (newest-first) summary list. */
export function neighbours(
  summaries: EditionSummary[],
  number: number,
  timeZone: string = DEFAULT_TIMEZONE,
): { previous: EditionLink | null; next: EditionLink | null } {
  const link = (s: EditionSummary) => editionLink(s, timeZone);
  const older = summaries
    .filter((s) => s.number < number)
    .sort((a, b) => b.number - a.number);
  const newer = summaries
    .filter((s) => s.number > number)
    .sort((a, b) => a.number - b.number);
  return {
    previous: older[0] ? link(older[0]) : null,
    next: newer[0] ? link(newer[0]) : null,
  };
}

/**
 * The stored placement, or undefined when the API sent none.
 *
 * A row without a page is not a placement: `page` is what the reader groups by,
 * so an older API that omits the block leaves the edition on the flow layout
 * rather than drawing it at page "".
 */
function placementFrom(entry: EditionItemEntry): Placement | undefined {
  const page = text(legacyField(entry, "page"));
  if (!page) return undefined;
  const rowSpan = numberOf(legacyField(entry, "row_span"));
  return {
    page,
    row: numberOf(legacyField(entry, "row")) ?? 0,
    col: numberOf(legacyField(entry, "col")) ?? 0,
    colSpan: numberOf(legacyField(entry, "col_span")) ?? 1,
    rowSpan: rowSpan ?? 1,
    lines: numberOf(legacyField(entry, "lines")) ?? rowSpan ?? 1,
    sectionKey: entry.section_key ?? null,
    blockKey: text(legacyField(entry, "block_key")),
    role: text(legacyField(entry, "role")),
    part: numberOf(legacyField(entry, "part")) ?? null,
    parts: numberOf(legacyField(entry, "parts")) ?? null,
    blockStart: numberOf(legacyField(entry, "block_start")) ?? null,
    blockEnd: numberOf(legacyField(entry, "block_end")) ?? null,
    continuesOnPage: text(legacyField(entry, "continues_on_page")),
    continuedFromPage: text(legacyField(entry, "continued_from_page")),
  };
}

function numberOf(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value)
    ? value
    : undefined;
}

function geometryFrom(
  raw: Record<string, unknown> | null | undefined,
): PageGeometry | undefined {
  if (!raw) return undefined;
  const widthPx = numberOf(raw.width_px);
  const heightPx = numberOf(raw.height_px);
  const contentWidthPx = numberOf(raw.content_width_px);
  const contentHeightPx = numberOf(raw.content_height_px);
  if (widthPx === undefined || heightPx === undefined) return undefined;
  return {
    page: text(raw.page) ?? "a4",
    columns: numberOf(raw.columns) ?? 12,
    gutterPx: numberOf(raw.gutter_px) ?? 12,
    widthPx,
    heightPx,
    contentWidthPx: contentWidthPx ?? widthPx,
    contentHeightPx: contentHeightPx ?? heightPx,
    contract: contractFrom(raw.contract),
  };
}

/**
 * The page contract the composer froze on the edition (docs/composition-engine.md).
 * Absent on editions composed before it, which render with their old band.
 */
function contractFrom(raw: unknown): PageContract | undefined {
  if (!raw || typeof raw !== "object") return undefined;
  const box = raw as Record<string, unknown>;
  const typePx =
    box.type_px && typeof box.type_px === "object" ? box.type_px : {};
  const sizes: Record<string, number> = {};
  for (const [key, value] of Object.entries(
    typePx as Record<string, unknown>,
  )) {
    const size = numberOf(value);
    if (size !== undefined) sizes[key] = size;
  }
  const brief =
    box.brief && typeof box.brief === "object"
      ? (box.brief as Record<string, unknown>)
      : {};
  const ladder = Array.isArray(box.type_ladder)
    ? box.type_ladder.filter(
        (value): value is number => typeof value === "number",
      )
    : [];
  return {
    mastheadRows: numberOf(box.masthead_rows) ?? 6,
    sectionBandRows: numberOf(box.section_band_rows) ?? 2,
    sharedLabelRows: numberOf(box.shared_label_rows) ?? 2,
    panelHeaderRows: numberOf(box.panel_header_rows) ?? 2,
    panelFooterRows: numberOf(box.panel_footer_rows) ?? 1,
    entryMax: numberOf(box.entry_max) ?? 24,
    typePx: sizes,
    typeLadder: ladder,
    textColumnsMinSpan: numberOf(box.text_columns_min_span) ?? 7,
    plateAspect: pair(box.plate_aspect),
    brief: {
      headlineLines: numberOf(brief.headline_lines) ?? 2,
      bodyLines: numberOf(brief.body_lines) ?? 6,
      // Absent on editions composed before the source row existed.
      sourceRows: numberOf(brief.source_rows) ?? 1,
    },
  };
}

function pair(raw: unknown): [number, number] | null {
  if (!Array.isArray(raw) || raw.length !== 2) return null;
  const [wide, tall] = raw;
  return typeof wide === "number" &&
    typeof tall === "number" &&
    wide > 0 &&
    tall > 0
    ? [wide, tall]
    : null;
}

/** The composer's bounded output for a reading unit (`display` on the API entry). */
function displayFrom(
  raw: Record<string, unknown> | null | undefined,
): ItemDisplay | undefined {
  if (!raw) return undefined;
  const brief =
    raw.brief && typeof raw.brief === "object"
      ? (raw.brief as Record<string, unknown>)
      : null;
  const display: ItemDisplay = {};
  const source = text(brief?.source);
  if (brief) {
    display.brief = {
      headline: text(brief.headline) ?? "",
      text: text(brief.text) ?? "",
      headline_lines: numberOf(brief.headline_lines) ?? 0,
      body_lines: numberOf(brief.body_lines) ?? 0,
      truncated: brief.truncated === true,
      // The source line the composer charged: absent on older editions,
      // and then the renderer draws no source line (page-contract §4).
      ...(source ? { source } : {}),
      // The compact pixel-charged brief (TASK-DK0093): the renderer selects the CSS
      // from the stored flag, so it must survive the adapter.
      ...(brief.compact === true ? { compact: true } : {}),
    };
  }
  // The block label the composer charged in the rows above a brief block (page-contract §7).
  const label = text(raw.label);
  if (label) display.label = label;
  // why: the frozen facts state why a block printed as it did · docs/composition-engine.md
  const presented = isRecord(raw.presented_as) ? raw.presented_as : null;
  if (presented) {
    const as: PresentedAs = {};
    for (const key of ['look', 'width', 'look_adjusted_from', 'look_because', 'width_because'] as const) {
      const value = text(presented[key]);
      if (value) as[key] = value;
    }
    if (typeof presented.span === 'number') as.span = presented.span;
    if (Object.keys(as).length > 0) display.presented_as = as;
  }
  // why: the composer's resolved reading unit and look are frozen here · ADR-0093
  const look = text(raw.look);
  if (look) display.look = look;
  const unit = text(raw.unit);
  if (unit) display.unit = unit;
  const day = text(raw.day);
  if (day) display.day = day;
  // why: the pointer is the page the composer resolved after the solve · ADR-0147
  const pointer = text(raw.pointer);
  if (pointer) display.pointer = pointer;
  const aspect = raw.aspect;
  if (Array.isArray(aspect) && aspect.length === 2) {
    const [wide, tall] = aspect.map((one) => (typeof one === "number" ? one : 0));
    if (wide && tall) display.aspect = [wide, tall];
  }
  if (raw.truncated === true) display.truncated = true;
  if (raw.plate === false) display.plate = false;
  // why: a summary pointer is kept, never recomputed · ADR-0147
  if (raw.summary === true) display.summary = true;
  // The index sheet's own head and listing (`TASK-DK0340`). The stored edition writes them a row
  // whose `display.index` is the plan's record in words, and the drawer prints what it states.
  const index =
    raw.index && typeof raw.index === "object"
      ? (raw.index as Record<string, unknown>)
      : null;
  if (index) {
    display.index = {
      headline: text(index.headline) ?? "",
      text: text(index.text) ?? "",
    };
  }
  const runs = runsFrom(raw.runs);
  if (runs) display.runs = runs;
  return Object.keys(display).length > 0 ? display : undefined;
}

/**
 * The composer's drawing plan for one part: text runs, spanning figures and the
 * inline pictures inside a run. Unknown entries are dropped, not guessed.
 */
function runsFrom(raw: unknown): PageRun[] | undefined {
  if (!Array.isArray(raw)) return undefined;
  const runs: PageRun[] = [];
  for (const entry of raw) {
    if (!isRecord(entry)) continue;
    const from = numberOf(entry.from);
    const to = numberOf(entry.to);
    const block = numberOf(entry.block);
    const rows = numberOf(entry.rows);
    if (entry.kind === "text" && from !== undefined && to !== undefined)
      runs.push({ kind: "text", from, to });
    else if (
      entry.kind === "figure" &&
      block !== undefined &&
      rows !== undefined
    )
      runs.push({ kind: "figure", block, rows });
    else if (entry.kind === "inline" && block !== undefined && rows !== undefined)
      runs.push({ kind: "inline", block, rows });
  }
  return runs.length > 0 ? runs : undefined;
}

function typeSpecFrom(
  raw: Record<string, unknown> | null | undefined,
): TypeSpec | undefined {
  if (!raw) return undefined;
  const sizePx = numberOf(raw.size_px);
  const leadingPx = numberOf(raw.leading_px);
  if (sizePx === undefined || leadingPx === undefined) return undefined;
  return {
    family: text(raw.family) ?? "serif",
    weight: numberOf(raw.weight) ?? 400,
    sizePx,
    leadingPx,
    columnPx: numberOf(raw.column_px) ?? 0,
  };
}

/** The cut totals, or undefined when the API sent none and nothing was cut. */
function quietFrom(detail: EditionDetailResponse): QuietSection[] | undefined {
  const quiet = detail.quiet_sections ?? [];
  if (quiet.length === 0) return undefined;
  return quiet.map((section) => ({
    key: section.section_key,
    title: section.title,
    empty: section.empty,
  }));
}

function notesFrom(detail: EditionDetailResponse): EditionNote[] | undefined {
  const notes = detail.notes ?? [];
  if (notes.length === 0) return undefined;
  return notes.map((note) => ({
    key: note.section_key,
    title: note.title,
    text: note.text,
    page: note.page,
    row: note.row,
  }));
}

function cutsFrom(detail: EditionDetailResponse): CutCounts | undefined {
  const window = detail.cut_window_count ?? 0;
  const seen = detail.cut_seen_count ?? 0;
  // The detail payload sends the two reasons separately and no total.
  const total = window + seen;
  if (total === 0) return undefined;
  return { window, seen, total };
}
