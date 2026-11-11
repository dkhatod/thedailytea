/**
 * Assess browser facts for one drawn sheet.
 *
 * This is the half that looks at the page rather than the plan. Every check here compares what
 * the browser drew with what the sheet was given: a placement's ink against the rows it was
 * allocated, and one element's ink against another's. Nothing here judges taste, and nothing here
 * measures the ink `scrollHeight` reports — a legitimate overhang (a float, a multicol overhang, a
 * negative margin) makes `scrollHeight` lie in both directions, so the checks measure the visible
 * line boxes instead and the finding says so.
 */

/** A subpixel of browser rounding is not a clipped line, and a shared edge is not an overlap. */
const TOLERANCE_PX = 1;

/**
 * One line box, read at the boundary where a browser rect becomes evidence.
 *
 * A rect is either a whole, finite, upright box, or it is not an observation at all. This is the
 * only place that decides: the four sides must be finite, no side may be reversed (`left <= right`,
 * `top <= bottom`), a line box must hold a line (`height > 0`), and a box the sheet's own edge cuts
 * is not the box the reader saw. A rect that fails becomes `incomplete` with that reason and the
 * rect itself; it never becomes a silent zero and it never becomes a pass.
 *
 * `bounds` is the sheet's own extent in the same CSS pixels as the rects. `null` means the caller
 * did not state it, so clipping cannot be checked — the other four rules still apply.
 */
function readLineBox(rect, bounds) {
  if (!Array.isArray(rect) || rect.length !== 4) return { why: 'truncated-rect' };
  const [left, top, right, bottom] = rect;
  if (![left, top, right, bottom].every((side) => Number.isFinite(side))) return { why: 'non-finite-side' };
  if (left > right) return { why: 'reversed-horizontal' };
  if (top > bottom) return { why: 'reversed-vertical' };
  if (right === left || bottom === top) return { why: 'empty-line-box' };
  if (bounds && (left < -TOLERANCE_PX || top < -TOLERANCE_PX ||
      right > bounds.width + TOLERANCE_PX || bottom > bounds.height + TOLERANCE_PX)) return { why: 'cut-by-the-sheet' };
  return { box: { left, top, right, bottom } };
}

/**
 * Ink that leaves the placement it was given.
 *
 * `regions` is what the browser measured, one row per `[data-item]` on the sheet:
 * `{ item, role, row, span, row_px, allocated_px, ink_px }`, where `ink_px` is the lowest visible
 * line box inside the placement, measured from the placement's own top. A placement whose ink
 * runs past its allocation draws over whatever the plan put next, which is the defect this check
 * exists for: the audit used to compare body text with the *sheet*, and a collision inside the
 * sheet could not fail it.
 *
 * `null` for a number means the browser did not measure it, which is `incomplete`, never a pass.
 */
export function findRegionOverflow(page, regions, tolerance = TOLERANCE_PX) {
  const failures = [];
  let measured = 0;
  for (const region of regions ?? []) {
    if (!Number.isFinite(region?.allocated_px) || !Number.isFinite(region?.ink_px)) continue;
    measured += 1;
    const over = region.ink_px - region.allocated_px;
    if (over > tolerance) {
      failures.push({
        code: 'reader.region-overflow',
        page,
        item: region.item ?? null,
        role: region.role ?? null,
        row: region.row ?? null,
        // Both numbers, because a reader of the finding has to be able to check the arithmetic.
        allocated_px: round(region.allocated_px),
        ink_px: round(region.ink_px),
        over_px: round(over)
      });
    }
  }
  return { failures, measured };
}

/**
 * Two elements' ink in the same place.
 *
 * `entries` is one row per element that owns drawn text:
 * `{ text, tag, cls, ancestors: [index], rects: [[left, top, right, bottom], ...] }`, one rect per
 * line box, in the sheet's own CSS pixels. `ancestors` holds the indices of that element's
 * ancestors *within this list*, so containment is not collision: an element cannot collide with
 * the element it is inside, or with one inside it. Two siblings that share an edge within
 * `tolerance` do not collide either.
 *
 * The finding names both elements' text prefixes and both rects. A prefix is truncated: a finding
 * is evidence that two things were printed in one place, not a copy of the paper.
 *
 * Every rect is read by `readLineBox` before it is compared. An element whose rects are not all
 * observations is unmeasured: `measured` does not count it, `unmeasured` names the reason and the
 * rect, and a rect that was not read is compared with nothing. The element's readable line boxes
 * are still compared, so a malformed sibling cannot launder a collision between the elements that
 * were measured, and it cannot hide one either.
 *
 * `measured` is sticky-false per element: one unreadable line box makes the element incomplete for
 * the page, whatever a later rect says. A page is not measured because most of it was readable, and
 * a good observation does not overwrite a missing one — the missing line is still missing. A
 * genuine collision between two observed line boxes still fails the page, whatever else is malformed.
 */
export function findTextOverlap(page, entries, tolerance = TOLERANCE_PX, bounds = null) {
  const failures = [];
  const unmeasured = [];
  const list = Array.isArray(entries) ? entries : [];
  // Index-aligned with `list`: `ancestors` holds indices into that list, so nothing is dropped.
  const read = list.map((entry) => {
    const rects = [];
    const stated = Array.isArray(entry?.rects) ? entry.rects : [];
    // Sticky-false: set only here, never back to true. A later valid rect may not restore it.
    let whole = stated.length > 0;
    if (!whole) {
      unmeasured.push({ code: 'reader.rect-not-measured', page, text: prefix(entry?.text),
        element: describe(entry), reason: 'no-line-boxes', rect: null });
    }
    for (const one of stated) {
      const result = readLineBox(one, bounds);
      if (result.box) { rects.push(result.box); continue; }
      whole = false;
      unmeasured.push({ code: 'reader.rect-not-measured', page, text: prefix(entry?.text),
        element: describe(entry), reason: result.why, rect: Array.isArray(one) ? [...one] : one });
    }
    return { entry, rects, whole };
  });
  for (let i = 0; i < read.length; i += 1) {
    if (read[i].rects.length === 0) continue;
    for (let j = i + 1; j < read.length; j += 1) {
      if (read[j].rects.length === 0) continue;
      if (inside(read[i].entry, read[j].entry, j, i) || inside(read[j].entry, read[i].entry, i, j)) continue;
      const worst = worstOverlap(read[i].rects, read[j].rects, tolerance);
      if (!worst) continue;
      failures.push({
        code: 'reader.text-overlap',
        page,
        a: { text: prefix(read[i].entry.text), element: describe(read[i].entry), rect: worst.a },
        b: { text: prefix(read[j].entry.text), element: describe(read[j].entry), rect: worst.b },
        overlap_px: { x: round(worst.x), y: round(worst.y) },
        measured: 'visible line boxes, not element boxes'
      });
    }
  }
  return { failures, measured: read.filter((row) => row.whole).length, unmeasured };
}

/** `a` is an ancestor of `b` (or the same element): containment, which is not a collision. */
function inside(a, b, bIndex, aIndex) {
  if (!Array.isArray(b?.ancestors)) return false;
  return b.ancestors.includes(aIndex) || a === b;
}

function worstOverlap(left, right, tolerance) {
  let worst = null;
  for (const a of left) {
    for (const b of right) {
      const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (x <= tolerance || y <= tolerance) continue;
      const area = x * y;
      if (!worst || area > worst.area) worst = { area, x, y, a, b };
    }
  }
  return worst;
}

function describe(entry) {
  const tag = String(entry?.tag ?? 'element').toLowerCase();
  const cls = String(entry?.cls ?? '').split(/\s+/).filter(Boolean)[0];
  return cls ? `${tag}.${cls}` : tag;
}

function prefix(text) {
  const said = String(text ?? '').replace(/\s+/g, ' ').trim();
  return said.length > 32 ? `${said.slice(0, 32)}…` : said;
}

function round(value) {
  return Math.round(value * 10) / 10;
}

/** Assess browser facts. This heuristic flags a page for editorial review; it never fails for taste. */
export function assessPage({
  page,
  plannedColumns,
  drawnColumns,
  columnLines,
  continuedOnNextPage,
  overflowPx,
  regions,
  entries,
  bounds = null
}) {
  const failures = [];
  const editorial = [];
  if (Number.isFinite(plannedColumns) && Number.isFinite(drawnColumns) && plannedColumns !== drawnColumns) {
    failures.push({ code: 'reader.grid-columns', page, planned: plannedColumns, drawn: drawnColumns });
  }
  // A subpixel of browser rounding is not a clipped line.
  if (Number.isFinite(overflowPx) && overflowPx > TOLERANCE_PX) {
    failures.push({ code: 'reader.overflow', page, overflow_px: Math.round(overflowPx * 10) / 10 });
  }
  // Two checks, two findings: a placement too small for its own ink says nothing about two
  // elements sharing one place, and vice versa. A page that fires both proves neither.
  const bound = findRegionOverflow(page, regions);
  const collided = findTextOverlap(page, entries, TOLERANCE_PX, bounds);
  failures.push(...bound.failures, ...collided.failures);
  if (plannedColumns === 2 && continuedOnNextPage === true && columnLines?.length === 2 &&
      columnLines[0] >= 8 && columnLines[1] <= 3) {
    editorial.push({ code: 'column.possible-avoidable-gap', page, column_lines: columnLines,
      note: 'The story continues, but the second column has at most three observed lines. Check whether suitable material could fit.' });
  }
  // A page whose placements were not observed is not a page this check passed.
  const complete = Number.isFinite(plannedColumns) && Number.isFinite(drawnColumns) &&
    Number.isFinite(overflowPx) && Array.isArray(columnLines) &&
    Array.isArray(regions) && regions.length > 0 && bound.measured === regions.length &&
    Array.isArray(entries) && collided.measured === entries.length;
  return { page, mechanical: failures.length ? 'fail' : complete ? 'pass' : 'incomplete', failures, editorial,
    // A rect that was not an observation is a reason, never a zero: it names the element, the
    // reason and the rect, and it makes this page `incomplete` (unless a real finding fails it).
    unmeasured: collided.unmeasured,
    evidence: { planned_columns: plannedColumns, drawn_columns: drawnColumns, column_lines: columnLines,
      continued_on_next_page: continuedOnNextPage, overflow_px: Number.isFinite(overflowPx) ? Math.round(overflowPx * 10) / 10 : null,
      regions_measured: bound.measured, text_elements_measured: collided.measured,
      text_elements_unmeasured: (Array.isArray(entries) ? entries.length : 0) - collided.measured,
      fit_by: 'visible line boxes against the placement rows the sheet was given' } };
}
