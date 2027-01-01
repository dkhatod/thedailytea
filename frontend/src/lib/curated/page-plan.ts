/**
 * The page plan, as the reader sees it: the frozen display list the composer
 * measured (docs/archive/curated-edition-implementation-plan-2026-11.md §2.2, §2.10; the schema
 * is `backend/app/curated/contracts/page_plan.py`).
 *
 * The reader draws these values and measures nothing. This module holds the
 * shape, the frame lookup and the document order; it decides no geometry.
 */

import type {
  BlockKind,
  BlockRef,
  Clip,
  Filter,
  FitCode,
  FormPrimitiveMarks,
  LedgerNumber,
  NativeFace,
  Page,
  PagePlan,
  Palette,
  PictureRendition,
  Primitive,
  PrimitiveRef,
  PrimitiveRole,
  PrimitiveType,
  ReaderPage,
  ReaderPagePlan,
  ReaderPrimitive,
  ShapeGeometry,
  StructuredReason,
  TextLine,
  Tone,
  Transform
} from './page-plan-wire';

export type {
  BlockKind,
  BlockRef,
  Clip,
  Filter,
  FitCode,
  FormPrimitiveMarks,
  LedgerNumber,
  NativeFace,
  Page,
  PagePlan,
  Palette,
  PictureRendition,
  Primitive,
  PrimitiveRef,
  PrimitiveRole,
  PrimitiveType,
  ReaderPage,
  ReaderPagePlan,
  ReaderPrimitive,
  ShapeGeometry,
  StructuredReason,
  TextLine,
  Tone,
  Transform
} from './page-plan-wire';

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
export function luminance(hex: string): number | null {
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
export function contrastRatio(one: string, other: string): number | null {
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
