export interface PlacementEvidence {
  item: string | null;
  role?: string | null;
  row?: string | null;
  allocated_px: number | null;
  ink_px: number | null;
  /** The placement's own box in the sheet's pixels, `[l, t, r, b]`: the second reading compares it. */
  box?: number[] | null;
  /** The height one allocated row is worth, as the grid declares it. */
  row_px?: number | null;
  rows_allocated?: number | null;
  /** `ceil(ink_px / row_px)`: how many rows the ink actually needs. */
  rows_needed?: number | null;
  /** `ink_px / rows_allocated`: the per-row cost that separates a wrong unit from a short plan. */
  px_per_row?: number | null;
  /** One entry per allocated row, empty rows included: what the row carried and how tall it ran. */
  rows?: { row: number; lines: number; ink_px: number; carried: string[] }[];
  /** What the plan reserved for the head, and what the headline actually drew. */
  head_reserved_px?: number;
  head?: { drawn_px: number | null; lines: number | null; measure_px: number | null };
  body?: { reserved_px?: number; drawn_px: number | null };
  picture?: { reserved_px?: number; drawn_px: number | null };
}
export interface TextEntryEvidence {
  text: string;
  tag: string;
  cls: string;
  /** Indices, inside this list, of the element's ancestors: containment is not collision. */
  ancestors: number[];
  /** One rect per line box, `[left, top, right, bottom]`, in the sheet's CSS pixels. */
  rects: number[][];
  /** The clipping ancestors between this element and the sheet, nearest first, by `tag.class`. */
  clips?: string[];
  /** The lines an ancestor actually cut, with both boxes and the characters it swallowed. */
  clipped?: ClippedLine[];
}
/** One line an ancestor cuts away: where it was laid out, and how much of it survives. */
export interface ClippedLine {
  by: string;
  ancestor: number[];
  line: number[];
  visible: number[];
  lost_px: { x: number; y: number };
  chars_lost: number;
  hidden: string;
}
export interface PageEvidence {
  page: number;
  plannedColumns: number | null;
  drawnColumns: number | null;
  columnLines: number[] | null;
  continuedOnNextPage: boolean | null;
  overflowPx: number | null;
  regions?: PlacementEvidence[];
  entries?: TextEntryEvidence[];
  /**
   * The sheet's own extent, in the same CSS pixels as the entry rects. A rect the sheet's edge cuts
   * is not an observation. `null` or absent means the caller did not state it: clipping is then
   * not checked, and every other rule still applies.
   */
  bounds?: { width: number; height: number } | null;
  /**
   * The caller's second reading of the same sheet, a wait after the first: `{ overflowPx, regions }`.
   * When given and disagreeing by more than a pixel the page is `incomplete`, with
   * `reader.unstable-measurement` naming both numbers. Absent means no stability claim is made.
   */
  again?: { overflowPx: number | null; regions?: PlacementEvidence[] } | null;
  /** Typefaces the sheet asked for that failed to load: its line boxes are not the reader's. */
  fontsFailed?: number;
}
export interface Finding { code: string; page: number; [key: string]: unknown }
/** A line of type an ancestor hides: text a reader cannot read. */
export interface TextClipped extends Finding {
  code: 'reader.text-clipped';
  text: string;
  element: string;
  by: string | null;
  line: number[] | null;
  ancestor: number[] | null;
  visible: number[] | null;
  lost_px: { x: number; y: number };
  chars_lost: number | null;
  hidden: string | null;
}
export function unionFindings(planFindings: Finding[] | null | undefined,
  pages: { failures?: Finding[] }[] | null | undefined): Finding[];
export function findTextClipped(page: number, entries: TextEntryEvidence[] | null | undefined, tolerance?: number): {
  failures: TextClipped[];
};
/** A typeface that never loaded: the sheet was drawn in a face the paper does not use. */
export interface FontNotLoaded extends Finding { code: 'reader.font-not-loaded'; fonts_failed: number }
/** Two readings of one number that do not agree: `first` and `second` are both numbers, both named. */
export interface UnstableMeasurement extends Finding {
  code: 'reader.unstable-measurement';
  item: string | null;
  what: 'page-ink' | 'placement' | 'allocated' | 'ink' | 'box';
  first: number | number[] | null;
  second: number | number[] | null;
}
export function findUnstableMeasurement(page: number, first: { overflowPx: number | null; regions?: PlacementEvidence[] } | null | undefined,
  second: { overflowPx: number | null; regions?: PlacementEvidence[] } | null | undefined, tolerance?: number): {
  findings: UnstableMeasurement[];
  stable: boolean;
};
/** A rect that was not an observation, with the reason and the rect as it arrived. */
export interface RectNotMeasured extends Finding {
  code: 'reader.rect-not-measured';
  text: string;
  element: string;
  reason: 'truncated-rect' | 'non-finite-side' | 'reversed-horizontal' | 'reversed-vertical' | 'empty-line-box' | 'cut-by-the-sheet' | 'no-line-boxes';
  rect: number[] | null;
}
/**
 * Does each block's ink fit the box the plan reserved for it? A head finding carries four numbers:
 * the plan's `head_px`, the height drawn, the line count and the longest line's measure.
 */
export function findBoxFit(page: number, regions: PlacementEvidence[] | null | undefined,
  bounds?: { width: number; height: number } | null, tolerance?: number): { failures: Finding[] };
/** The first row whose ink passes its own row unit, with what the row carried. */
export function firstOverfullRow(region: PlacementEvidence, tolerance?: number): {
  row: number | null;
  ink_px: number;
  over_px: number;
  lines: number | null;
  carried: string[];
} | null;
export function findRegionOverflow(page: number, regions: PlacementEvidence[] | null | undefined, tolerance?: number): {
  failures: Finding[];
  measured: number;
};
export function findTextOverlap(page: number, entries: TextEntryEvidence[] | null | undefined, tolerance?: number,
  bounds?: { width: number; height: number } | null): {
  failures: Finding[];
  measured: number;
  unmeasured: RectNotMeasured[];
};
export function assessPage(input: PageEvidence): {
  page: number;
  mechanical: 'pass' | 'fail' | 'incomplete';
  failures: Finding[];
  editorial: Finding[];
  unmeasured: (RectNotMeasured | FontNotLoaded)[];
  unstable: UnstableMeasurement[];
  evidence: { planned_columns: number | null; drawn_columns: number | null; column_lines: number[] | null;
    continued_on_next_page: boolean | null; overflow_px: number | null;
    regions_measured: number; text_elements_measured: number; text_elements_unmeasured: number;
    readings: 1 | 2; unstable_measurements: number | null; fonts_failed: number; fit_by: string };
};
