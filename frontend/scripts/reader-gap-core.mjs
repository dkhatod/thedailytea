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
    if (over <= tolerance) continue;
    failures.push({
      code: 'reader.region-overflow',
      page,
      item: region.item ?? null,
      role: region.role ?? null,
      row: region.row ?? null,
      // Both numbers, because a reader of the finding has to be able to check the arithmetic.
      allocated_px: round(region.allocated_px),
      ink_px: round(region.ink_px),
      over_px: round(over),
      // The terms a page total hides: what the placement was given, what it printed, the row unit,
      // and the per-row cost. A 2.3x short allocation and a row unit 1.5px too small are different
      // faults, and only these three numbers tell them apart.
      row_px: rowUnit(region) === null ? null : round(rowUnit(region)),
      rows_allocated: Number.isFinite(region.rows_allocated) ? region.rows_allocated : null,
      rows_needed: Number.isFinite(region.rows_needed) ? region.rows_needed : null,
      px_per_row: Number.isFinite(region.px_per_row) ? round(region.px_per_row) : null,
      // And the row where the ink first passes the row it was given: the unit of the repair.
      first_row: firstOverfullRow(region, tolerance)
    });
  }
  return { failures, measured };
}

/** The height one allocated row is worth: the grid's own unit, or the allocation divided by it. */
function rowUnit(region) {
  if (Number.isFinite(region?.row_px) && region.row_px > 0) return region.row_px;
  if (Number.isFinite(region?.rows_allocated) && region.rows_allocated > 0 &&
      Number.isFinite(region?.allocated_px)) return region.allocated_px / region.rows_allocated;
  return null;
}

/**
 * The first row that printed more than its own row unit.
 *
 * A placement can be short by ten rows and every row can be exact: then no row is named and the
 * shortfall is the allocation's. It can also be short by a pixel and a half on every row of thirty
 * — the row unit is wrong, and this names the first row where that is visible, with what the row
 * carried. A row the browser did not measure is skipped, never counted as empty.
 */
export function firstOverfullRow(region, tolerance = TOLERANCE_PX) {
  const unit = rowUnit(region);
  if (unit === null) return null;
  for (const row of region.rows ?? []) {
    if (!Number.isFinite(row?.ink_px)) continue;
    if (row.ink_px <= unit + tolerance) continue;
    return { row: row.row ?? null, ink_px: round(row.ink_px), over_px: round(row.ink_px - unit),
      lines: Number.isFinite(row.lines) ? row.lines : null,
      carried: Array.isArray(row.carried) ? [...row.carried] : [] };
  }
  return null;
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
 * rect, and a rect that was not read is compared with nothing. Decided: an element we cannot fully
 * read is not an element we can clear, so its readable line boxes stay in the comparison — dropping
 * them would let one unreadable line erase a printed collision.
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

/**
 * The report's one list of findings.
 *
 * A report whose summary can disagree with its detail is a report nobody can quote: a page could
 * fail while `mechanical.findings` stayed empty, and the two readers of the same fact would be two
 * authors. So the list is derived here, once, from the plan half and the pages — same objects, page
 * order, nothing accumulated separately. Anything that wants to count findings counts this.
 */
export function unionFindings(planFindings, pages) {
  return [...(planFindings ?? []), ...(pages ?? []).flatMap((page) => page?.failures ?? [])];
}

/**
 * Does the ink fit the box the plan reserved for it?
 *
 * A row crossing is not a fault: a display headline is meant to span several rows, and a line can
 * cross an arbitrary row boundary because of where it started. The question a reader can answer is
 * about boxes — the head's reservation, the body's, the picture's, the placement's, the sheet's — so
 * each is asked separately, with the plan's number beside the drawn one.
 *
 * The four head numbers are the point: the plan's reservation (`head_px`), the height the headline
 * drew, how many lines it used, and the width of its longest line. A head that legitimately spans
 * three rows and stays inside its reserved box is a pass; a head whose ink passes the reservation is
 * a failure even if every row it crosses is fine.
 *
 * A box the plan did not state is `null` and is not checked: absence is not a pass, and it is said.
 */
export function findBoxFit(page, regions, bounds = null, tolerance = TOLERANCE_PX) {
  const failures = [];
  const said = (value) => (Number.isFinite(value) ? round(value) : null);
  for (const region of Array.isArray(regions) ? regions : []) {
    const item = region?.item ?? null;
    const head = region?.head;
    if (Number.isFinite(head?.drawn_px) && Number.isFinite(region?.head_reserved_px) &&
        head.drawn_px > region.head_reserved_px + tolerance) {
      failures.push({ code: 'reader.head-overflow', page, item,
        // The four numbers, so the finding can be checked without the plan or the browser.
        head_px: said(region.head_reserved_px), drawn_px: said(head.drawn_px),
        lines: Number.isFinite(head.lines) ? head.lines : null, measure_px: said(head.measure_px),
        over_px: said(head.drawn_px - region.head_reserved_px) });
    }
    for (const [code, box, reserved] of [['reader.body-overflow', region?.body, region?.body?.reserved_px],
      ['reader.picture-overflow', region?.picture, region?.picture?.reserved_px]]) {
      if (!Number.isFinite(box?.drawn_px) || !Number.isFinite(reserved)) continue;
      if (box.drawn_px <= reserved + tolerance) continue;
      failures.push({ code, page, item, reserved_px: said(reserved), drawn_px: said(box.drawn_px),
        over_px: said(box.drawn_px - reserved) });
    }
    // The placement's own box against the sheet: a box that leaves the sheet is not a fit at all.
    if (bounds && Array.isArray(region?.box) && region.box.length === 4 && region.box.every(Number.isFinite)) {
      const [left, top, right, bottom] = region.box;
      if (left < -tolerance || top < -tolerance || right > bounds.width + tolerance ||
          bottom > bounds.height + tolerance) {
        failures.push({ code: 'reader.placement-off-sheet', page, item, box: region.box.map(said),
          sheet: { width: said(bounds.width), height: said(bounds.height) } });
      }
    }
  }
  return { failures };
}

/**
 * Text an ancestor cuts away.
 *
 * A line box is where the text was laid out, not what the reader can see: an ancestor with
 * `overflow` other than `visible` paints only the part of the glyph inside its own box. The browser
 * measures that — per line, the clipping ancestor, both boxes, and the characters whose own box the
 * ancestor swallows — and this check turns each cut line into a finding. Clipped text is text a
 * reader cannot read, so it is a mechanical failure, not a note for an editor.
 *
 * One direction matters as much as the other: an ancestor that cuts only leading, whitespace or
 * padding removes no glyph, and the browser reports it as uncut (it compares glyph boxes). A layout
 * that clips harmlessly therefore does not fire, and a line fully inside every ancestor passes.
 */
export function findTextClipped(page, entries, tolerance = TOLERANCE_PX) {
  const failures = [];
  for (const entry of Array.isArray(entries) ? entries : []) {
    for (const cut of entry?.clipped ?? []) {
      const lostX = Number.isFinite(cut?.lost_px?.x) ? cut.lost_px.x : 0;
      const lostY = Number.isFinite(cut?.lost_px?.y) ? cut.lost_px.y : 0;
      if (lostX <= tolerance && lostY <= tolerance) continue;
      failures.push({
        code: 'reader.text-clipped',
        page,
        text: prefix(entry.text),
        element: describe(entry),
        by: cut.by ?? null,
        line: Array.isArray(cut.line) ? cut.line : null,
        ancestor: Array.isArray(cut.ancestor) ? cut.ancestor : null,
        visible: Array.isArray(cut.visible) ? cut.visible : null,
        lost_px: { x: round(lostX), y: round(lostY) },
        chars_lost: Number.isFinite(cut.chars_lost) ? cut.chars_lost : null,
        hidden: typeof cut.hidden === 'string' ? cut.hidden : null,
        measured: 'glyph boxes against every clipping ancestor'
      });
    }
  }
  return { failures };
}

/**
 * Two readings of one sheet, taken a wait apart: is either of them a fact?
 *
 * A rectangle read while the page is still moving is a sample, and one sample is not evidence. The
 * audit therefore reads each sheet twice and requires the two readings to agree: the page's ink
 * (`overflowPx`) and, for every placement, what it was allocated, the ink inside it, and its own
 * box. Agreement within `tolerance` is a measurement; disagreement is
 * `reader.unstable-measurement`, which names the item, which number disagreed, and **both** numbers,
 * so a reader of the finding can see the size of the doubt instead of a verdict.
 *
 * `first` and `second` are `{ overflowPx, regions }`. A field either reading did not fill in is not
 * compared: `incomplete` already says so elsewhere, and two absences agree with each other.
 */
export function findUnstableMeasurement(page, first, second, tolerance = TOLERANCE_PX) {
  const findings = [];
  const drifts = (a, b) => {
    if (!Number.isFinite(a) || !Number.isFinite(b)) return false;
    return Math.abs(a - b) > tolerance;
  };
  // Both numbers, both named, and `null` for a number the reading did not have — never a zero.
  const shown = (value) => (Number.isFinite(value) ? round(value) : null);
  const note = (item, what, before, after) => findings.push({
    code: 'reader.unstable-measurement', page, item: item ?? null, what,
    first: Array.isArray(before) ? before : shown(before),
    second: Array.isArray(after) ? after : shown(after) });
  if (drifts(first?.overflowPx, second?.overflowPx)) note(null, 'page-ink', first.overflowPx, second.overflowPx);
  const rows = (one) => new Map((one?.regions ?? []).map((region) => [region?.item ?? '', region]));
  const before = rows(first);
  const after = rows(second);
  for (const [item, a] of before) {
    const b = after.get(item);
    if (!b) { note(item, 'placement', a.ink_px ?? null, null); continue; }
    for (const [what, field] of [['allocated', 'allocated_px'], ['ink', 'ink_px']]) {
      if (drifts(a[field], b[field])) note(item, what, a[field], b[field]);
    }
    const boxA = Array.isArray(a.box) ? a.box : null;
    const boxB = Array.isArray(b.box) ? b.box : null;
    if (boxA && boxB && boxA.some((side, i) => drifts(side, boxB[i]))) note(item, 'box', boxA, boxB);
  }
  for (const item of after.keys()) {
    if (!before.has(item)) note(item, 'placement', null, after.get(item).ink_px ?? null);
  }
  return { findings, stable: findings.length === 0 };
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

/**
 * Assess browser facts. This heuristic flags a page for editorial review; it never fails for taste.
 *
 * `again` is the caller's second reading of the same sheet — `{ overflowPx, regions }` — taken a
 * wait after the first. When it is given and disagrees, the page is `incomplete` and
 * `reader.unstable-measurement` names both numbers: an unstable sheet is not a page with a defect,
 * it is a page nobody measured. When it is absent the audit makes no stability claim and says so in
 * `evidence.readings`.
 */
export function assessPage({
  page,
  plannedColumns,
  drawnColumns,
  columnLines,
  continuedOnNextPage,
  overflowPx,
  regions,
  entries,
  bounds = null,
  again = null,
  fontsFailed = 0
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
  const cut = findTextClipped(page, entries);
  const fit = findBoxFit(page, regions, bounds);
  failures.push(...bound.failures, ...collided.failures, ...cut.failures, ...fit.failures);
  // A second reading is the difference between a measurement and a sample.
  const unstable = again ? findUnstableMeasurement(page, { overflowPx, regions }, again) : null;
  // A typeface that never loaded measured text in a face the paper does not use: the sheet was
  // drawn, but not with the font it was composed for, so its line boxes are not the reader's.
  const fonts = fontsFailed > 0 ? [{ code: 'reader.font-not-loaded', page, fonts_failed: fontsFailed }] : [];
  if (plannedColumns === 2 && continuedOnNextPage === true && columnLines?.length === 2 &&
      columnLines[0] >= 8 && columnLines[1] <= 3) {
    editorial.push({ code: 'column.possible-avoidable-gap', page, column_lines: columnLines,
      note: 'The story continues, but the second column has at most three observed lines. Check whether suitable material could fit.' });
  }
  // A page whose placements were not observed is not a page this check passed.
  const complete = Number.isFinite(plannedColumns) && Number.isFinite(drawnColumns) &&
    Number.isFinite(overflowPx) && Array.isArray(columnLines) &&
    Array.isArray(regions) && regions.length > 0 && bound.measured === regions.length &&
    Array.isArray(entries) && collided.measured === entries.length &&
    (unstable === null || unstable.stable) && fonts.length === 0;
  return { page, mechanical: failures.length ? 'fail' : complete ? 'pass' : 'incomplete', failures, editorial,
    // A rect that was not an observation is a reason, never a zero: it names the element, the reason
    // and the rect, and it makes this page `incomplete` (unless a real finding fails it).
    unmeasured: [...collided.unmeasured, ...fonts],
    // And so is a number the second reading did not confirm, on its own channel: it names what
    // disagreed and both numbers, and it makes this page `incomplete` in the same way.
    unstable: unstable?.findings ?? [],
    evidence: { planned_columns: plannedColumns, drawn_columns: drawnColumns, column_lines: columnLines,
      continued_on_next_page: continuedOnNextPage, overflow_px: Number.isFinite(overflowPx) ? Math.round(overflowPx * 10) / 10 : null,
      regions_measured: bound.measured, text_elements_measured: collided.measured,
      text_elements_unmeasured: (Array.isArray(entries) ? entries.length : 0) - collided.measured,
      readings: again ? 2 : 1, unstable_measurements: unstable?.findings.length ?? null, fonts_failed: fontsFailed,
      fit_by: 'visible line boxes against the placement rows the sheet was given' } };
}
