export interface PlacementEvidence {
  item: string | null;
  role?: string | null;
  row?: string | null;
  allocated_px: number | null;
  ink_px: number | null;
}
export interface TextEntryEvidence {
  text: string;
  tag: string;
  cls: string;
  /** Indices, inside this list, of the element's ancestors: containment is not collision. */
  ancestors: number[];
  /** One rect per line box, `[left, top, right, bottom]`, in the sheet's CSS pixels. */
  rects: number[][];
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
}
export interface Finding { code: string; page: number; [key: string]: unknown }
/** A rect that was not an observation, with the reason and the rect as it arrived. */
export interface RectNotMeasured extends Finding {
  code: 'reader.rect-not-measured';
  text: string;
  element: string;
  reason: 'truncated-rect' | 'non-finite-side' | 'reversed-horizontal' | 'reversed-vertical' | 'empty-line-box' | 'cut-by-the-sheet' | 'no-line-boxes';
  rect: number[] | null;
}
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
  unmeasured: RectNotMeasured[];
  evidence: { planned_columns: number | null; drawn_columns: number | null; column_lines: number[] | null;
    continued_on_next_page: boolean | null; overflow_px: number | null;
    regions_measured: number; text_elements_measured: number; text_elements_unmeasured: number;
    fit_by: string };
};
