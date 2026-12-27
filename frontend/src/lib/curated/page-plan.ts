/**
 * The page plan, as the reader sees it: the frozen display list the composer
 * measured (docs/archive/curated-edition-implementation-plan-2026-11.md §2.2, §2.10; the schema
 * is `backend/app/curated/contracts/page_plan.py`).
 *
 * The reader draws these values and measures nothing. This module holds the
 * shape, the frame lookup and the document order; it decides no geometry.
 */

export type PrimitiveType =
  "text" | "line" | "picture" | "rule" | "marks" | "rows" | "shape";

/** One mark in a shape primitive's own box, in px from its top-left (ADR-0122 item 1). */
export interface ShapeGeometry {
  kind: "path" | "circle" | "arc" | "polygon";
  d?: string | null;
  cx?: number | null;
  cy?: number | null;
  r?: number | null;
  start_deg?: number | null;
  sweep_deg?: number | null;
  points?: [number, number][];
  fill?: Tone | null;
  fill_hex?: string | null;
  stroke?: Tone | null;
  stroke_hex?: string | null;
  stroke_px?: number;
  opacity?: number | null;
}

/** A stated rotation/skew and the axis-aligned bounds the composer measured after it. */
export interface Transform {
  rotate_deg?: number;
  skew_x_deg?: number;
  skew_y_deg?: number;
  origin: [number, number];
  bounds_px: [number, number, number, number];
}

/** What cuts a primitive's drawing: a shape, a subject mask, or a matting model's cut-out. */
export interface Clip {
  shape?: ShapeGeometry | null;
  mask?: string | null;
  mask_columns?: number | null;
  mask_model?: string | null;
  cutout_src?: string | null;
  cutout_model?: string | null;
  holds_px?: number | null;
}

/** A tone treatment from the picture's own palette: two inks, one ink, or a screen. */
export interface Filter {
  kind: "duotone" | "screentone" | "one_colour" | "noise";
  dark_hex?: string | null;
  light_hex?: string | null;
  ink_hex?: string | null;
  pitch_px?: number | null;
  angle_deg?: number;
  alpha?: number | null;
}

export type PrimitiveRole =
  | "masthead"
  | "title"
  | "credit"
  | "deck"
  | "heading"
  | "body"
  | "label"
  | "note"
  | "folio"
  | "picture"
  | "rule"
  | "marks"
  | "row"
  | "numeral"
  | "ground";

import type { PageRole } from "./page-roles";

/** One line, already broken by the composer, with its measured width. */
export interface TextLine {
  text: string;
  width_px: number;
  /** How far this line starts past the primitive's left edge: a drop cap's cap width. */
  indent_px?: number;
  tail?: string | null;
  tail_w_px?: number;
}

/** The form decision carried by one drawn part; the reader draws it, not the form. */
export interface FormPrimitiveMarks {
  route_id: string;
  form: string;
  plane?: "atmosphere" | "art" | "type" | null;
  cross?: boolean;
  fill_src?: string | null;
  /** The source picture's focal share for a glyph fill, never a second picture. */
  fill_focal?: [number, number] | null;
  fill_colour?: string | null;
  fill_fallback?: { tone: "chalk" | "ink" | "gold"; edge_px: number } | null;
  /** The ink a refused numeral fill prints in: the show's own colour, or the page's paper. */
  fill_ink?: string | null;
  focal?: [number, number] | null;
  fill_treatment?: "none" | "plane_art" | "scrim" | "numeral_fill" | null;
  monumental?: boolean;
  scale_role?: "display" | "small" | null;
  tint?: string | null;
  /** The work's own palette, measured at ingest and carried through the plan. */
  night?: string | null;
  accent?: string | null;
  ink?: string | null;
  /** Plane feather and local type scrim, both in pixels, both stated by style data. */
  feather_px?: number;
  scrim_px?: number;
  /** The solid part of the scrim, before it fades: the type's own column. */
  scrim_core_px?: number;
  scrim_side?: "left" | "right" | "bottom" | "top";
  kicker?: string | null;
  art_area_pct?: number | null;
  bleed?: boolean;
  rhythm?: string[];
}

/** One positioned thing on a page. */
export interface ReaderPrimitive {
  type: PrimitiveType;
  x_px: number;
  y_px: number;
  w_px: number;
  h_px: number;
  role: PrimitiveRole;
  cut?: string | null;
  size_px?: number | null;
  line_px?: number | null;
  /** Set as capitals: the plan's words are already capitals, so the reader draws them as they are. */
  caps?: boolean;
  /** The gap drawn after each character, in px, already counted in every line's `width_px`. */
  tracking_px?: number | null;
  /** A drop cap's measured line span: a type role, with no re-breaking in the reader. */
  initial_lines?: number | null;
  /** The drop cap's letter, carved out of `lines`: it takes its own box. */
  initial_text?: string | null;
  /** The cap's drawn size, from the face's cap-height metric (NR1d item 0b). */
  initial_font_px?: number | null;
  /** The story's end mark after this primitive's last line (owner, D138/D162). */
  end_mark?: {
    size_px: number;
    gap_px?: number;
    shape?: "square" | "circle" | "diamond";
    tone?: string;
  } | null;
  lines?: TextLine[];
  item_id?: string | null;
  /**
   * The item a press on this primitive opens. A story's title opens the story without being a
   * print of it: `item_id` says which piece a primitive belongs to, and naming a head's title
   * there moved a real day's route (7 Dec 2026). The same distinction `picture_item_id` makes.
   */
  open_item_id?: string | null;
  /** The page this primitive turns the reader to: a contents row's name and page number. */
  page_ref?: number | null;
  /** The canonical franchise id from stated media relations; one appearance per frame. */
  franchise_id?: string | null;
  /** Which slot of the form this prints, for the drawn hierarchy checks. */
  slot?: "lead" | "follower" | "index" | null;
  /** The page's one high-contrast edge on a wall sheet with no crossing numeral. */
  /** The edges of this box that draw the one-pixel hard line; absent means all four. */
  edges?: ("top" | "left" | "right" | "bottom")[];
  /** A picture's honest scale fact, written by flow (amendment 17/18). */
  /** Where a picture's own crop is centred, as `(fx, fy)` shares (SH1's choice, the reader's
   *  object-position). Absent keeps the centred crop every older plan draws. */
  picture_focal?: [number, number] | null;
  picture_scale?: {
    native_px?: [number, number] | null;
    factor?: number | null;
    basis?: "css_px" | "unstated";
    fit?: "cover" | "width" | "height" | "whole";
    role?: "detail" | "ground";
    treatment?: "none" | "plane_art" | "scrim" | "numeral_fill";
    px_source?: "decoded" | "header" | "address" | "stated" | "enlarged" | null;
    enlarged_from?: [number, number] | null;
    enlarged_model?: string | null;
    enlarged_sharpness?: number | null;
    enlarged_transform?: "enlarge-v3" | null;
    source_digest?: string | null;
    artifact_digest?: string | null;
  } | null;
  picture_rendition?: PictureRendition | null;
  /** Where a ground picture hangs in its box: `top` keeps a whole plate at the head. */
  anchor?: "top" | "fill";
  /** The item whose picture this is: a furniture still names the feature it stands beside. */
  picture_item_id?: string | null;
  group_id?: string | null;
  alt?: string | null;
  /** The stated picture credit; absent means no credit is printed. */
  credit?: string | null;
  /** A picture's image url: the reader fits it inside the box the plan states. */
  src?: string | null;
  picture_digest?: string | null;
  picture_placeholder?: boolean | null;
  /** A video's still: the reader draws a play mark on its box. */
  play?: boolean;
  /** The words a picture carries over it: a still's length. */
  badge?: string | null;
  /** A marks part's counts: the filled marks, and how many it draws (page kit §5). */
  marks_filled?: number | null;
  marks_of?: number | null;
  /** Which palette slot this draws in (step 2, DK0373): a slot, never a hex. */
  tone?: Tone;
  /** Which edge of its box a text primitive stands against (the mockup's right column). */
  align?: "left" | "right";
  /** The one form mark this part carries, stamped before the reader sees the plan. */
  form?: FormPrimitiveMarks | null;
  // ── The drawing vocabulary (ADR-0122). Every field is optional: a plan stored before it
  //    draws exactly as it did. ────────────────────────────────────────────────────────────
  /** A shape primitive's marks: grooves, bars, a slant band, a loupe. */
  shape?: ShapeGeometry[];
  transform?: Transform | null;
  clip?: Clip | null;
  /** The drawing order, stated. Absent keeps the plan's own document order. */
  z?: number | null;
  opacity?: number | null;
  /** `normal` is a knockout, `multiply` an overprint. */
  blend?: "normal" | "multiply" | null;
  filter?: Filter | null;
  /** A vertical run: the lines are one glyph each, measured by the composer. */
  writing_mode?: "horizontal" | "vertical";
  /** Type drawn as an outline with no fill (the atelier's numeral). */
  stroke_only?: boolean;
  stroke_px?: number | null;
  stroke_tone?: Tone;
}

export type BlockKind =
  | "paragraph"
  | "heading"
  | "quote"
  | "list"
  | "image"
  | "code"
  | "divider"
  | "table";

export interface LedgerNumber {
  key: string;
  value: number;
  unit: "minutes" | "items";
  sitting_minutes: number;
  item_ids?: string[];
  destination?: string | null;
}

export interface PictureRendition {
  w_px: number;
  h_px: number;
  box_px: [number, number];
  content_box?: [number, number, number, number] | null;
  state?: "stored" | "missing" | null;
  digest?: string | null;
  source_digest?: string | null;
  transform?: "rendition-v1" | null;
  media_type?: "image/webp" | null;
  stored_px?: [number, number] | null;
}

export interface Primitive extends ReaderPrimitive {
  initial_w_px?: number | null;
  block_index?: number | null;
  line_index?: number | null;
  note_n?: number | null;
  kind?: BlockKind | null;
  numbers?: LedgerNumber[];
}

export interface StructuredReason {
  kind: string;
  code: string;
  params: Record<string, unknown>;
}

/** The colour a primitive draws in, as a slot of the plan's palette (§2.10). */
export type Tone =
  | "ink"
  | "chalk"
  | "accent"
  | "stock"
  | "soft"
  | "paper"
  | "mat"
  | "hair"
  | "mid"
  | "head";

export interface Palette {
  stock: string;
  accent: string;
  /** The accent that reads on `paper` (ADR-0088 §6c); absent on a plan stored before it. */
  accent_paper?: string | null;
  paper: string;
  ink: string;
  chalk: string;
  soft: string;
  /** The muted ink on `stock`; absent on a plan stored before the field (ADR-0088 §6c). */
  muted_stock?: string | null;
  /** The pale mount under a whole picture, on the sheet; absent on an older plan. */
  mat?: string | null;
  /** The same mount on a stocked page: a lighter step of the Look's stock. */
  mat_stock?: string | null;
  /**
   * The three rule tones on the inner sheet: the page's own ink at the sheet's hair (14%),
   * mid (24%) and head (62%) share of the type (`tokens.json` `rule`). Absent on a plan
   * stored before the tones were data, and the reader keeps the ink.
   */
  hair?: string | null;
  mid?: string | null;
  head?: string | null;
  /** The same three tones on the Look's stock, its own type at the same shares. */
  hair_stock?: string | null;
  mid_stock?: string | null;
  head_stock?: string | null;
}

export interface BlockRef {
  group_id: string;
  item_id: string;
  part: number;
  of_parts: number;
}

export interface FitCode {
  step: number;
  code: string;
  params: Record<string, unknown>;
}

/** A primitive's address in the plan, used to state the document order (§2.9). */
export interface PrimitiveRef {
  page_n: number;
  index: number;
}

export interface ReaderPage {
  n: number;
  role: PageRole;
  section?: string;
  stock?: boolean;
  /** A department's own Look; absent means the edition's palette. */
  palette?: Palette | null;
  primitives: ReaderPrimitive[];
  blocks?: BlockRef[];
  refs?: Record<string, number>;
}

export interface Page extends ReaderPage {
  desk?: string;
  shape?: string | null;
  slack_px: number;
  primitives: Primitive[];
  fit?: FitCode[];
  feats?: string[];
  rids?: string[];
  continued_from?: number | null;
  continued_on?: number | string | null;
  air?: boolean;
  finding?: StructuredReason | null;
  reasons?: StructuredReason[];
}

export interface ReaderPagePlan {
  schema_version: string;
  edition_id: string;
  frame_id: string;
  palette: Palette; /**
   * The colours print uses: white paper and black ink (page kit §6). The plan states
   * them, so a printed sheet resolves no style and a screen reader's colours never
   * reach the page.
   */
  print_palette?: Palette;
  pages: ReaderPage[];
  reading_order?: PrimitiveRef[];
  /**
   * How many pages the whole plan has. The reader fetches one page at a time and
   * learns the total from the first slice (`backend/app/services/reader_plan.py`);
   * absent on an older or fixture plan, where `pages.length` is the count.
   */
  page_count?: number;
  /**
   * The Mincho cut to this frame's own native titles (art-direction §8). The composer
   * cuts the movement's face to exactly the edition's glyphs so a kanji title is one
   * hand; absent when every title is kana, and on every plan stored before the face was
   * data, when a page draws the movement's own cut.
   */
  native_face?: NativeFace | null;
}

export interface PagePlan extends ReaderPagePlan {
  provenance?: {
    engine: string;
    engine_version: string;
    style_name: string;
    style_version: string;
    contract_versions: Record<string, string>;
  };
  pages: Page[];
  badness?: number | null;
  scale_step?: number;
  ledger?: Record<string, unknown>;
  printed_bodies?: Record<string, unknown>;
  findings?: StructuredReason[];
  score?: Record<string, unknown> | null;
}

/**
 * The edition's own Mincho, carried by the plan (`contracts/page_plan.py` `NativeFace`).
 *
 * `family` is `curated-native-<hash>` and `base` is the shipped cut it extends, so the
 * reader stacks this face in front of the movement's own Mincho: one design, two files.
 */
export interface NativeFace {
  hash: string;
  family: string;
  base: string;
  glyphs: string;
  bytes: number;
  /** The subset woff2, base64: the plan carries the bytes the page draws. */
  woff2_b64: string;
}

/** A frame's page box, at 96 dpi. Absent from the plan: the style owns it (§2.7). */
export interface Frame {
  width_px: number;
  height_px: number;
}

/**
 * Step 1 draws the A4 desktop frame only (page kit §2: 794 × 1123 px). A style
 * declares more frames at step 7; until the plan carries its own box, an
 * unknown id falls back to the extents the composer actually used.
 */
const FRAMES: Record<string, Frame> = {
  a4: { width_px: 794, height_px: 1123 },
  // The phone frame the style declares (paper.json). A plan that names a frame this
  // table does not know is measured from its own primitives, below.
  phone: { width_px: 390, height_px: 844 },
};

export function frameOf(plan: ReaderPagePlan): Frame {
  const known = FRAMES[plan.frame_id.toLowerCase()];
  if (known) return known;
  let width = 0;
  let height = 0;
  for (const page of plan.pages) {
    for (const p of page.primitives) {
      width = Math.max(width, p.x_px + p.w_px);
      height = Math.max(height, p.y_px + p.h_px);
    }
  }
  return { width_px: Math.ceil(width), height_px: Math.ceil(height) };
}

/**
 * A page's primitives in document order: the plan's `reading_order` when it
 * states one, and the composer's own order otherwise (it appends as it pours).
 */
export function orderedPrimitives(plan: ReaderPagePlan, page: ReaderPage): ReaderPrimitive[] {
  const order = plan.reading_order ?? [];
  if (order.length === 0) return page.primitives;
  const rank = new Map<number, number>();
  for (const ref of order) {
    if (ref.page_n !== page.n) continue;
    rank.set(ref.index, rank.size);
  }
  return page.primitives
    .map((primitive, index) => ({
      primitive,
      key: rank.get(index) ?? rank.size + index,
    }))
    .sort((a, b) => a.key - b.key)
    .map((entry) => entry.primitive);
}

/** Every text line in the plan, in document order — what the parity rig measures. */
export function textLines(plan: ReaderPagePlan): Array<{
  page_n: number;
  role: PrimitiveRole;
  cut: string;
  size_px: number;
  line_px: number;
  text: string;
  width_px: number;
}> {
  const out = [];
  for (const page of plan.pages) {
    for (const primitive of orderedPrimitives(plan, page)) {
      if (primitive.type !== "text") continue;
      for (const line of primitive.lines ?? []) {
        out.push({
          page_n: page.n,
          role: primitive.role,
          cut: primitive.cut ?? "",
          size_px: primitive.size_px ?? 0,
          line_px: primitive.line_px ?? 0,
          text: line.text,
          width_px: line.width_px,
        });
      }
    }
  }
  return out;
}

/**
 * The colour a text primitive draws in: the palette slot the plan states, else the
 * one its role takes. `chalk` reads as ink because the page has already resolved
 * which ink reads on its ground (`textColourOn`); `soft` is the muted ink.
 */
export function textTone(primitive: ReaderPrimitive): Tone {
  // The plan's stated slot wins. `chalk` is the palette's *light* ink on a page that
  // resolved a dark ground (page kit §6: "the paper colour on dark stock"), so type over a
  // cover's art prints chalk — the tone is the composer's decision about the ground, and a
  // reader that folded it back to `ink` printed a masthead invisibly on the art it named
  // (cover A, round 3). The house pages state `ink`, so nothing they draw moves.
  if (primitive.tone === "paper" || primitive.tone === "stock" || primitive.tone === "chalk")
    return primitive.tone;
  if (primitive.tone === "soft") return "soft";
  if (primitive.tone === "accent") return "accent";
  if (primitive.role === "label" || primitive.role === "note") return "accent";
  return "ink";
}

/**
 * A muted ink: the page's own readable colour at reduced strength, so it mutes on
 * paper and on the stock alike (the browser composites it over the page). 0.68 keeps
 * the muted type over the 4.5 floor on the cream sheet; 0.62 composited to 4.34
 * (ADR-0088 §6c). A colour this cannot read — a `color-mix`, a named colour — is left
 * as it stands.
 */
export function mutedColour(hex: string, strength = 0.68): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  const alpha = Math.round(Math.min(Math.max(strength, 0), 1) * 255);
  return `${hex}${alpha.toString(16).padStart(2, "0")}`;
}

/** WCAG 2.1 relative luminance of an sRGB hex, or `null` for a colour this cannot read. */
function luminance(hex: string): number | null {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return null;
  const [r, g, b] = [1, 3, 5].map((at) => {
    const channel = Number.parseInt(hex.slice(at, at + 2), 16) / 255;
    return channel <= 0.04045
      ? channel / 12.92
      : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG 2.1 contrast between two colours; `null` when either is not a hex. */
function contrastRatio(one: string, other: string): number | null {
  const first = luminance(one);
  const second = luminance(other);
  if (first === null || second === null) return null;
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
}

/** The colour text takes on a background. */
export function textColourOn(palette: Palette, background: string): string {
  const ground = luminance(background);
  return ground !== null && ground < 0.5 ? palette.chalk : palette.ink;
}

/**
 * The accent a page prints, by its ground (ADR-0088 §6c). The plan states both accents: the
 * Look's `accent` reads on its stock, `accent_paper` on the inner sheet. A dark ground keeps
 * the stock accent, so the cover never changes; a light ground takes the sheet accent, and a
 * plan stored before that field existed keeps `accent` rather than the reader inventing one.
 */
export function accentOn(palette: Palette, background: string): string {
  const ground = luminance(background);
  if (ground !== null && ground < 0.5) return palette.accent;
  const sheet = palette.accent_paper;
  const reads = sheet != null && (contrastRatio(sheet, background) ?? 0) >= 4.5;
  return reads && sheet ? sheet : palette.accent;
}

/**
 * The colour a rule draws in: the slot the plan states, else the ink. The three tones are
 * data (D12): `hair` separates rows, `mid` divides a group, `head` opens a desk or a section
 * (`tokens.json` `rule`), and the plan resolves each on both grounds in `Plan.svelte`'s
 * palette. `soft` draws a muted divider, `accent` an accent rule, `mat` a picture's mount.
 */
const RULE_TONES = new Set<Tone>([
  "soft",
  "accent",
  "mat",
  "hair",
  "mid",
  "head",
  "stock",
  // A rule on a dark ground is the palette's light ink (DT1: a cream rule could not be stated).
  "chalk",
]);

export function ruleTone(primitive: ReaderPrimitive): Tone {
  const tone = primitive.tone;
  return tone && RULE_TONES.has(tone) ? tone : "ink";
}

/**
 * The mat's slot on this page's ground. The plan states both resolved tints; a plan stored
 * before them shows no tint rather than the reader inventing a colour (ADR-0088 §6c's
 * two-ground precedent).
 */
export function matOn(palette: Palette, background: string): string {
  const ground = luminance(background);
  const stated =
    ground !== null && ground < 0.5 ? palette.mat_stock : palette.mat;
  return stated ?? background;
}

/** The element a heading role prints as (plan §2.9: a heading is a heading element). */
export function headingLevel(role: PrimitiveRole): 1 | 2 | 3 | null {
  if (role === "masthead") return 1;
  if (role === "title") return 2;
  if (role === "heading") return 3;
  return null;
}
