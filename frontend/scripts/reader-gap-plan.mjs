/**
 * The plan half of the reader gap check: five facts a plan can break.
 *
 * These are **mechanical**. Each one is a comparison of numbers the plan already states, so a
 * finding means the plan contradicts itself or a rule no reviewer has to judge. Taste lives in
 * `reader-gap-editorial.mjs`, which never fails a build.
 *
 * Nothing here reads a file. The caller hands in parsed JSON — the pinned plan, and a reference
 * plan when it has one — so the same code runs against a private snapshot and against a plan a
 * test built in memory. `harness-local/slice/out` is never an input.
 *
 * Five, in the order they are checked:
 *
 * 1. **Every block accounted** — the lead item's body, as its own segmentation states it, is
 *    covered by blocks it prints, blocks it excludes, and blocks the extraction could not settle.
 *    A block in none of the three is named with the item and the block index.
 * 2. **Reading order** — for one item the drawn block indices never go backwards, unless the row
 *    itself states the move (`deferred_from_page`: a picture pushed to the next page), and a block
 *    is drawn once: each declared part prints once, and an unsplit block prints on one page.
 * 3. **Page identity** — a page that opens a piece draws that piece's head, and on a page with two
 *    placements both heads name different pieces.
 * 4. **Page count** — the pages the plan states are the pages the reader drew, and a stated close
 *    page draws. No drawn count means `incomplete`, never a pass.
 * 5. **Σ free** — the edition's free space, `sum(capacity_for(box, role, number) - used_px)` over
 *    the pages that carry regions, may not rise against a reference plan unless the page count
 *    fell. The finding states its unit and its scope.
 */

/** Roles that print a piece's own head. A `briefs` or a `close` page prints furniture, not a head. */
const PRINTING_ROLES = new Set([
  'front',
  'reading',
  'catch-up',
  'department',
  'feature',
  'turn',
  'photo_essay'
]);

/** "A1", "B1" past 26 pages: the composer's own page alphabet, as the reader labels sheets. */
export function pageLabel(index) {
  return `${String.fromCharCode(65 + Math.floor(index / 26) % 26)}${(index % 26) + 1}`;
}

/** The page's label as the plan states it, or the alphabet's own name for its position. */
export function labelOf(plan, index) {
  return plan.pages?.[index]?.folio?.label ?? pageLabel(index);
}

/** Which item a page belongs to. A plan written before per-page items has one item per edition. */
export function itemOf(page, lead) {
  return page?.item ?? lead;
}

/**
 * Which item a **region's** rows index: the region's own, else the page's.
 *
 * A block index is meaningful only inside one body (`TASK-DK0291`), and a page may carry a second
 * placement: page 6 of `long-read` A4 prints `item-00`'s blocks 40..43 in its first region and
 * `item-09`'s blocks 0..2 in its second. Keying the rows on the page's item attributed another
 * body's indices to the page's story and reported a reading-order inversion and a duplicate that do
 * not exist. Every reader of a plan needs this one answer, so it is answered here once.
 */
export function regionItem(page, region, lead) {
  return region?.item ?? itemOf(page, lead);
}

/** The edition's lead item: the one whose segmentation the plan publishes. */
export function leadItem(plan) {
  return plan.lead?.item ?? null;
}

/** Every row a page prints, in drawing order, with the region it sits in. */
export function bodyRows(page, lead = null) {
  const rows = [];
  for (const region of page?.regions ?? []) {
    for (const row of region.blocks?.body ?? []) {
      if (typeof row.block === 'number') {
        rows.push({ ...row, region, item: regionItem(page, region, lead) });
      }
    }
  }
  return rows;
}

/** The plan's name in a finding, so a number never travels without the paper it came from. */
export function planName(plan, options = {}) {
  const name = options.name ?? plan.label ?? plan.geometry?.format ?? 'plan';
  return options.shape ? `${name} ${options.shape}` : `${name}`;
}

/** The head a page draws: what the browser saw, else the title the plan states for the region. */
function headsOf(plan, index, drawn) {
  // A page the browser measured speaks for itself; a page it did not is read from the plan. An
  // empty list from the browser is a finding, not the same thing as a page nobody measured.
  if (drawn && Array.isArray(drawn.heads)) return drawn.heads;
  const titles = [];
  for (const region of plan.pages[index]?.regions ?? []) {
    const title = (region.blocks?.title ?? '').trim();
    if (title) titles.push(title);
  }
  return titles;
}

/**
 * Invariant 1 — every block accounted.
 *
 * The lead's body length is the furthest end its own segmentation states; a block below that
 * length reaches no page, no exclusion and no unresolved row is a block the plan lost. The plan
 * publishes only the lead's segmentation and exclusions, so another item's holes are reported as
 * notes: calling them lost would be a claim the plan's own fields cannot support.
 */
export function checkAccounting(plan, scope) {
  const findings = [];
  const notes = [];
  const lead = leadItem(plan);
  const printed = new Map();
  for (const page of plan.pages ?? []) {
    for (const row of bodyRows(page, lead)) {
      const item = row.item;
      if (!printed.has(item)) printed.set(item, new Set());
      printed.get(item).add(row.block);
    }
  }
  const excluded = new Set();
  for (const row of plan.exclusions ?? []) {
    for (let block = Number(row.start); block < Number(row.end); block += 1) excluded.add(block);
  }
  const unresolved = new Set();
  for (const row of plan.unresolved ?? []) {
    const block = Number(row.reason?.params?.block ?? row.at);
    if (Number.isFinite(block)) unresolved.add(block);
  }
  const held = new Set((plan.held ?? []).map((row) => row.item));
  const body = (plan.segments ?? []).reduce((end, segment) => Math.max(end, Number(segment.end) || 0), 0);

  let checked = 0;
  if (lead && body > 0) {
    const onPage = printed.get(lead) ?? new Set();
    const missing = [];
    for (let block = 0; block < body; block += 1) {
      if (!onPage.has(block) && !excluded.has(block) && !unresolved.has(block)) missing.push(block);
    }
    checked = body;
    for (const block of missing) {
      findings.push({
        code: 'plan.block-unaccounted',
        scope,
        item: lead,
        block,
        detail: `${lead} block ${block} of ${body} is printed on no page, named by no exclusion and left unresolved by nothing`
      });
    }
  } else {
    notes.push({
      code: 'plan.accounting-unstated',
      scope,
      detail: 'the plan states no segmentation for its lead, so no item has a stated body length to count against'
    });
  }
  for (const [item, onPage] of printed) {
    if (item === lead || held.has(item)) continue;
    const highest = Math.max(...onPage);
    const missing = [];
    for (let block = 0; block <= highest; block += 1) if (!onPage.has(block)) missing.push(block);
    if (missing.length) {
      notes.push({
        code: 'plan.accounting-headless-item',
        scope,
        item,
        blocks: missing,
        detail: `${item} prints no page for block(s) ${missing.join(', ')} below its highest printed block; the plan publishes no segmentation or exclusion for this item, so this may be one of its own exclusions`
      });
    }
  }
  for (const [kind, row] of Object.entries(plan.accounting ?? {})) {
    const source = Number(row?.source ?? 0);
    const rest = Number(row?.printed ?? 0) + Number(row?.excluded ?? 0);
    if (source !== rest) {
      findings.push({
        code: 'plan.accounting-sums',
        scope,
        kind,
        source,
        printed: Number(row?.printed ?? 0),
        excluded: Number(row?.excluded ?? 0),
        detail: `${kind}: source ${source} against printed ${Number(row?.printed ?? 0)} + excluded ${Number(row?.excluded ?? 0)} = ${rest}`
      });
    }
  }
  return { findings, notes, checked };
}

/**
 * Invariant 2 — reading order, and a continuation drawn once.
 *
 * Two facts per item. The drawn block indices never go backwards; a row that does is a finding
 * unless the row itself states the move (`deferred_from_page`), which the paper records as a
 * decision. And a block is drawn once: each part the plan declares prints exactly one page, and a
 * block with no part prints on one page only. A missing part is the silent half of the same
 * defect — the story would lose its lines instead of repeating them.
 */
export function checkReadingOrder(plan, scope) {
  const findings = [];
  const recorded = [];
  const lead = leadItem(plan);
  const order = [];
  plan.pages?.forEach((page, index) => {
    for (const row of bodyRows(page, lead)) {
      const item = row.item;
      if (!order[item]) order[item] = [];
      order[item].push({ page: index + 1, row });
    }
  });
  for (const [item, rows] of Object.entries(order)) {
    for (let at = 1; at < rows.length; at += 1) {
      const before = rows[at - 1];
      const now = rows[at];
      if (before.row.block <= now.row.block) continue;
      const move = {
        code: 'plan.block-deferred',
        scope,
        item,
        page: now.page,
        block: now.row.block,
        after_block: before.row.block,
        from_page: now.row.deferred_from_page ?? null
      };
      if (now.row.deferred_from_page == null) {
        findings.push({
          ...move,
          code: 'plan.reading-order',
          detail: `${item} prints block ${now.row.block} on page ${now.page} after block ${before.row.block}, and the row states no reason`
        });
      } else {
        recorded.push({
          ...move,
          detail: `${item} block ${now.row.block} draws on page ${now.page}, moved from page ${now.row.deferred_from_page}`
        });
      }
    }
    const parts = new Map();
    for (const { page, row } of rows) {
      const key = row.block;
      if (!parts.has(key)) parts.set(key, []);
      parts.get(key).push({ page, part: row.part ?? null });
    }
    for (const [block, drawn] of parts) {
      const seen = new Set();
      for (const one of drawn) {
        const key = one.part?.index ?? 'whole';
        if (seen.has(key)) {
          findings.push({
            code: 'plan.block-drawn-twice',
            scope,
            item,
            block,
            page: one.page,
            part: key === 'whole' ? 'whole' : Number(key),
            detail: `${item} block ${block} is drawn ${key === 'whole' ? 'whole' : `as part ${key}`} more than once (again on page ${one.page})`
          });
        }
        seen.add(key);
      }
      const declared = drawn.find((one) => one.part?.of);
      if (declared) {
        const of = Number(declared.part.of);
        const missing = [];
        for (let index = 1; index <= of; index += 1) if (!seen.has(index)) missing.push(index);
        if (missing.length) {
          findings.push({
            code: 'plan.block-part-missing',
            scope,
            item,
            block,
            of,
            missing,
            detail: `${item} block ${block} says it prints in ${of} parts; part(s) ${missing.join(', ')} draw on no page`
          });
        }
      }
    }
  }
  return { findings, recorded };
}

/**
 * Invariant 3 — page identity.
 *
 * A page that opens **an item** draws that item's head, and the head is a title the plan states for
 * the page. A page carrying two placements names both: two regions that state one title is a page
 * whose second story arrived unnamed, whether or not the reader repeats a continuation's title.
 *
 * A page that starts a new *passage* inside an item (a section mark, `jump_in` null and not the
 * item's first page) is not a page that opens a piece: whether its mark prints is an editorial
 * question, and `reader-gap-editorial.mjs` asks it where it belongs.
 */
export function checkHeads(plan, scope, drawn = null) {
  const findings = [];
  const lead = leadItem(plan);
  plan.pages?.forEach((page, index) => {
    const rows = bodyRows(page, lead);
    if (!rows.length) return;
    // **A region says whether it opens a piece.** A continuation region carries no title and does
    // not open anything, even when it is the first page that prints its item: page 7 of `long-read`
    // A4 continues `item-09` whose opening was page 6, and reading "this page's item is new" as
    // "this page opens it" asked a continuation for a head it must not have (`TASK-DK0349`).
    const opening = rows.find((row) => (row.region?.role ?? '') !== 'continuation') ?? null;
    // A page whose every region continues another sheet opens nothing, and that is the only thing
    // its `opening` is for. The two-placement rules below still apply to it: two placements under
    // one name is one name for two pieces whether or not either of them opens here.
    const item = opening?.item ?? itemOf(page, lead);
    const label = labelOf(plan, index);
    const heads = headsOf(plan, index, drawn?.[index]).filter((one) => one);
    const stated = (page.regions ?? []).map((region) => (region.blocks?.title ?? '').trim()).filter(Boolean);
    // The head that is right: what the plan states about **this piece** elsewhere on the page —
    // its segment's title, its running title, or the edition's lead. **Never the head being
    // checked**: reading the opening region's own title made `expected` agree with `heads` by
    // construction, so `plan.head-names-another` could not fire and a page headed with another
    // piece's title passed. A page's second placement is a different piece and the page's own
    // statements do not speak for it, so that region is answered none (2026-11-11, `TASK-DK0349`).
    const expected = item === itemOf(page, lead)
      ? [...new Set([
          (page.segment?.title ?? '').trim(),
          (page.running_title ?? '').trim(),
          item === plan.lead?.item ? (plan.lead?.title ?? '').trim() : ''
        ].filter(Boolean))]
      : [];
    if (opening && page.role && PRINTING_ROLES.has(page.role)) {
      if (heads.length === 0) {
        findings.push({
          code: 'plan.opening-head-missing',
          scope,
          page: index + 1,
          label,
          item,
          expected: expected[0] ?? stated[0] ?? null,
          detail: `page ${index + 1} (${label}) opens ${item}, whose head the plan states as ${(expected[0] ?? stated[0]) ? `“${expected[0] ?? stated[0]}”` : 'an unnamed piece'}, and draws no head`
        });
      } else if (expected.length && !heads.some((head) => expected.includes(head))) {
        findings.push({
          code: 'plan.head-names-another',
          scope,
          page: index + 1,
          label,
          item,
          drawn: heads,
          expected,
          detail: `page ${index + 1} (${label}) opens ${item} and its head says ${heads.map((head) => `“${head}”`).join(', ')}; the piece the plan states is ${expected.map((head) => `“${head}”`).join(', ')}`
        });
      }
    }
    const placements = (page.regions ?? []).filter((region) => (region.blocks?.body ?? []).length);
    if (placements.length < 2) return;
    // A title is expected **where a placement opens a piece**, not once per placement: a
    // continuation carries no title, and one title on a page of two placements is correct
    // (`long-read` A4 page 6: a continuation and an opening) (`TASK-DK0349`).
    const openings = placements.filter((region) => (region.role ?? '') !== 'continuation');
    const named = openings.filter((region) => (region.blocks?.title ?? '').trim());
    const distinct = [...new Set(stated)];
    // Two defects, one code. An **opening** that states no title is a piece that arrived unnamed.
    // And a page may not print two placements under **one name**: it promises two pieces and
    // gives the reader one word for both. Counting titles against *placements* asked a page for a
    // head its untitled continuation must not have (`mixed-day` A4 page 8: one opening, two
    // titles), so the second count is against the titles the page prints (`TASK-DK0349`).
    if (named.length !== openings.length || distinct.length < stated.length) {
      findings.push({
        code: 'plan.head-collapsed',
        scope,
        page: index + 1,
        label,
        placements: placements.length,
        stated,
        detail: `page ${index + 1} (${label}) carries ${placements.length} placement(s) under ${distinct.length} name(s), ${named.length} of its ${openings.length} opening(s) titled: ${stated.map((head) => `“${head}”`).join(', ')}`
      });
    }
    const headsDrawn = drawn ? [...new Set(heads)] : heads;
    if (drawn && heads.length >= 2 && headsDrawn.length !== heads.length) {
      findings.push({
        code: 'plan.head-collapsed-drawn',
        scope,
        page: index + 1,
        label,
        placements: placements.length,
        drawn: heads,
        detail: `page ${index + 1} (${label}) draws ${heads.length} placements under ${headsDrawn.length} name(s): ${heads.map((head) => `“${head}”`).join(', ')}`
      });
    }
  });
  return { findings };
}

/**
 * Invariant 4 — the page count, and the close page.
 *
 * `drawn` is what the browser found: `{ labels: [...], count }`. Without it the check has no
 * second opinion and says so; it never reports a matching count it did not see. A close page the
 * plan states and the reader does not draw is a finding, not a note: an edition that ends in the
 * plan and not on the page has lost its ending.
 */
export function checkPageCount(plan, scope, drawn) {
  const findings = [];
  const notes = [];
  const pages = plan.pages ?? [];
  const closeAt = pages.findIndex((page) => page.role === 'close');
  if (!drawn || !Number.isFinite(drawn.count)) {
    notes.push({
      code: 'plan.page-count-unmeasured',
      scope,
      plan_pages: pages.length,
      detail: `the plan states ${pages.length} page(s); the pages the reader draws need a browser and this run had none`
    });
  } else {
    if (drawn.count !== pages.length) {
      findings.push({
        code: 'plan.page-count',
        scope,
        plan_pages: pages.length,
        drawn_pages: drawn.count,
        detail: `the plan states ${pages.length} page(s) and the reader drew ${drawn.count}`
      });
    }
    const labels = new Set(drawn.labels ?? []);
    pages.forEach((page, index) => {
      const label = labelOf(plan, index);
      if (labels.has(label)) return;
      const closing = index === closeAt;
      findings.push({
        code: closing ? 'plan.close-not-drawn' : 'plan.page-not-drawn',
        scope,
        page: index + 1,
        label,
        role: page.role ?? null,
        detail: closing
          ? `page ${index + 1} (${label}) is the edition's close and no sheet was drawn for it`
          : `page ${index + 1} (${label}) is in the plan and no sheet was drawn for it`
      });
    });
  }
  return { findings, notes, close_page: closeAt >= 0 ? { page: closeAt + 1, label: labelOf(plan, closeAt) } : null };
}

/**
 * Invariant 5 — the edition's free space, in the plan's own numbers.
 *
 * `capacity_for(box, role, number)` is the page's room after its furniture, times its columns —
 * both of which the plan states per page (`reserve_px`, `grid.columns`) against `geometry.content_h`.
 * `used_px` is the plan's own estimate of what it filled. The sum runs over the pages that carry
 * regions: a close page is furniture by design, and counting it would report its whole room as
 * free space the paper could have printed on.
 */
export function freeSpace(plan, scope) {
  const contentH = Number(plan.geometry?.content_h);
  const unmeasured = [];
  let capacity = 0;
  let used = 0;
  let pages = 0;
  plan.pages?.forEach((page, index) => {
    if (!(page.regions ?? []).length) return;
    const reserve = Number(page.reserve_px ?? plan.geometry?.reserve?.[page.role ?? 'reading']);
    const columns = Number(page.grid?.columns);
    const filled = Number(page.used_px);
    if (!Number.isFinite(contentH) || !Number.isFinite(reserve) || !Number.isFinite(columns) ||
        columns < 1 || !Number.isFinite(filled)) {
      unmeasured.push({ page: index + 1, label: labelOf(plan, index), role: page.role ?? null });
      return;
    }
    pages += 1;
    capacity += Math.max(1, contentH - reserve) * columns;
    used += filled;
  });
  return {
    scope,
    unit: 'px of body room (a column of line heights, after the page\'s furniture, times its columns)',
    pages,
    unmeasured,
    capacity_px: Math.round(capacity * 10) / 10,
    used_px: Math.round(used * 10) / 10,
    free_px: Math.round((capacity - used) * 10) / 10
  };
}

/**
 * Invariant 5, compared — **advisory, never a gate**.
 *
 * A rise in Σ free space is conserved only under this move's assumptions: same candidate, same
 * constraints, a page that did not fall. Change any of them and the number means nothing, so a
 * red here would be a rule the harness cannot justify. A plan **may** legitimately spend more room
 * on a day that earned it. So this reports the number, its unit and its scope, and leaves the exit
 * code alone; the mechanical failure belongs to the invariants that are conserved by construction
 * (accounting, reading order, heads, page count). A reviewer asked for exactly this, and they are
 * right: *"the metric should stay advisory unless the candidate and constraints are explicit."*
 */
export function compareFreeSpace(plan, scope, reference, referenceScope) {
  const mine = freeSpace(plan, scope);
  const findings = [];
  const notes = [];
  if (!reference) {
    notes.push({
      code: 'plan.free-space-no-reference',
      scope,
      free_px: mine.free_px,
      unit: mine.unit,
      detail: `the edition holds ${mine.free_px} px free over ${mine.pages} page(s) with regions; no reference plan was supplied, so this is a number without a comparison`
    });
    return { findings, notes, free: mine, reference_free: null };
  }
  const theirs = freeSpace(reference, referenceScope);
  const both = !mine.unmeasured.length && !theirs.unmeasured.length && mine.pages > 0 && theirs.pages > 0;
  const rows = plan.pages?.length ?? 0;
  const referenceRows = reference.pages?.length ?? 0;
  if (!both) {
    notes.push({
      code: 'plan.free-space-unmeasured',
      scope,
      unmeasured: mine.unmeasured,
      reference_unmeasured: theirs.unmeasured,
      detail: 'a page states no reserve, no grid or no used_px, so the free space cannot be summed for both plans'
    });
    return { findings, notes, free: mine, reference_free: theirs };
  }
  const rose = mine.free_px - theirs.free_px;
  if (rose > 0.5 && rows >= referenceRows) {
    // A note, not a finding: the exit code is unchanged by this number, on purpose (`advisory`).
    notes.push({
      code: 'plan.free-space-rose',
      advisory: true,
      scope,
      free_px: mine.free_px,
      reference_free_px: theirs.free_px,
      rose_px: Math.round(rose * 10) / 10,
      pages: mine.pages,
      reference_pages: theirs.pages,
      page_count: rows,
      reference_page_count: referenceRows,
      unit: mine.unit,
      detail: `${scope}: free space rose by ${Math.round(rose * 10) / 10} px (${mine.free_px} against ${theirs.free_px}, unit: ${mine.unit}; pages with regions ${mine.pages} against ${theirs.pages}) while the page count did not fall (${rows} against ${referenceRows}). Advisory: a plan may spend more room on a day that earned it, and this comparison is conserved only when the candidate and the constraints are the same.`
    });
  } else {
    notes.push({
      code: 'plan.free-space-held',
      scope,
      free_px: mine.free_px,
      reference_free_px: theirs.free_px,
      pages: mine.pages,
      reference_pages: theirs.pages,
      unit: mine.unit,
      detail: `free space ${mine.free_px} px against ${theirs.free_px} px over ${mine.pages} page(s) with regions`
    });
  }
  return { findings, notes, free: mine, reference_free: theirs };
}

/**
 * The five invariants, as one verdict.
 *
 * `drawn` is the browser's page inventory (`{ labels, count }`) or null; `reference` is a parsed
 * reference plan and `referenceScope` its name. A finding is a failure; a note is what this run
 * could not see, and it keeps the run `incomplete` rather than making it a pass.
 */
export function checkPlan(plan, options = {}) {
  const scope = planName(plan, options);
  const referenceScope = options.reference
    ? planName(options.reference, { name: options.referenceName, shape: options.shape })
    : null;
  const found = [
    checkAccounting(plan, scope),
    checkReadingOrder(plan, scope),
    checkHeads(plan, scope, options.drawnPages ?? null),
    checkPageCount(plan, scope, options.drawn ?? null),
    compareFreeSpace(plan, scope, options.reference ?? null, referenceScope)
  ];
  const findings = found.flatMap((one) => one.findings);
  const notes = found.flatMap((one) => one.notes ?? []);
  return {
    scope,
    findings,
    notes,
    recorded: found[1].recorded ?? [],
    close_page: found[3].close_page ?? null,
    free_space: found[4].free ?? null,
    reference_free_space: found[4].reference_free ?? null
  };
}
