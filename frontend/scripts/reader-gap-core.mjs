/** Assess browser facts. This heuristic flags a page for editorial review; it never fails for taste. */
export function assessPage({ page, plannedColumns, drawnColumns, columnLines, continuedOnNextPage, overflowPx }) {
  const failures = [];
  const editorial = [];
  if (Number.isFinite(plannedColumns) && Number.isFinite(drawnColumns) && plannedColumns !== drawnColumns) {
    failures.push({ code: 'reader.grid-columns', page, planned: plannedColumns, drawn: drawnColumns });
  }
  // A subpixel of browser rounding is not a clipped line.
  if (Number.isFinite(overflowPx) && overflowPx > 1) {
    failures.push({ code: 'reader.overflow', page, overflow_px: Math.round(overflowPx * 10) / 10 });
  }
  if (plannedColumns === 2 && continuedOnNextPage === true && columnLines?.length === 2 &&
      columnLines[0] >= 8 && columnLines[1] <= 3) {
    editorial.push({ code: 'column.possible-avoidable-gap', page, column_lines: columnLines,
      note: 'The story continues, but the second column has at most three observed lines. Check whether suitable material could fit.' });
  }
  const complete = Number.isFinite(plannedColumns) && Number.isFinite(drawnColumns) &&
    Number.isFinite(overflowPx) && Array.isArray(columnLines);
  return { page, mechanical: failures.length ? 'fail' : complete ? 'pass' : 'incomplete', failures, editorial,
    evidence: { planned_columns: plannedColumns, drawn_columns: drawnColumns, column_lines: columnLines,
      continued_on_next_page: continuedOnNextPage, overflow_px: Number.isFinite(overflowPx) ? Math.round(overflowPx * 10) / 10 : null } };

}
