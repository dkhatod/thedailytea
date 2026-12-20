/**
 * The editorial half of the reader gap check: what a person should look at, page by page.
 *
 * This half **reports and never certifies**. It has no verdict, no exit code and no `pass`: every
 * answer is a sentence a reviewer can check against the page, or the word `incomplete`. The
 * mechanical half (`reader-gap-plan.mjs`) is where a build can fail.
 *
 * The four questions are answered from the plan's own facts and the browser's measurements — never
 * from taste. Where the facts cannot answer, the answer is `incomplete`, because a guess in this
 * report would be the "green for the wrong reason" the harness exists to avoid.
 *
 * Per page: the **movement** (what the page spends or carries), its **fill**, the piece it
 * **opens**, whether a continuation **leaves a hole** following material could have filled, and
 * whether a short page is a **stated** choice.
 */

import { bodyRows, itemOf, labelOf, leadItem } from './reader-gap-plan.mjs';

// why: roles that spend attention rather than carry it, keyed by archetypes.GESTURES · ADR-0088
const GESTURES = new Set(['feature', 'turn', 'photo_essay']);

/** A page drawing under this share of its room is short, and the report says so by name. */
export const SHORT_SHARE = 0.5;

/** The six facts of a refused opening, in the order a reviewer reads them. */
const REFUSAL_FACTS = [
  ['candidate', (params) => params.next_item, 'the candidate that would have opened here'],
  ['cost', (params) => params.needed_px, 'its real cost, in px of body room'],
  ['room', (params) => params.free_px, 'the room this page had'],
  ['ordering', null, 'the ordering consequence for the page it would have left'],
  ['decision', (params) => params.why, 'the decision, in the producer\'s own words'],
  ['drawn', null, 'the page as drawn']
];

/**
 * One refused opening, rendered.
 *
 * The six facts are already on the page (`page.opening_refused`, a `page.opening-declined` reason);
 * this report only puts them in the order a person can act on, so the reader of the report asks
 * *"was this the right choice?"* rather than *"did the counter fall?"*. A refused opening is not a
 * defect and never a failure: the denominator is what stops "target zero" becoming the new quota.
 */
export function refusalOf(page) {
  const reason = page.opening_refused ?? null;
  const params = reason?.params ?? null;
  if (!params) return null;
  const ordering = [params.own_last_px, params.own_last_block, params.own_last_whole_px, params.own_last_basis];
  const drawn = page.fill ?? null;
  return {
    code: reason.code ?? null,
    next_item: params.next_item ?? null,
    needed_px: params.needed_px ?? null,
    free_px: params.free_px ?? null,
    own_last_px: params.own_last_px ?? null,
    own_last_block: params.own_last_block ?? null,
    own_last_whole_px: params.own_last_whole_px ?? null,
    own_last_basis: params.own_last_basis ?? null,
    why: params.why ?? null,
    drawn_px: params.drawn_px ?? null,
    drawn_share: params.drawn_share ?? null,
    lines: [
      { fact: 'candidate', text: params.next_item ? `${params.next_item} would have opened here` : 'the candidate is not stated' },
      { fact: 'cost', text: Number.isFinite(params.needed_px) ? `it costs ${params.needed_px} px of body room` : 'its cost is not stated' },
      { fact: 'room', text: Number.isFinite(params.free_px) ? `this page had ${params.free_px} px free` : 'the room is not stated' },
      {
        fact: 'ordering',
        text: ordering.some((one) => one != null)
          ? `the page it would have left ends at block ${params.own_last_block ?? '?'} with ${params.own_last_px ?? '?'} px (whole block ${params.own_last_whole_px ?? '?'} px, basis ${params.own_last_basis ?? '?'})`
          : 'the ordering consequence is not stated'
      },
      { fact: 'decision', text: params.why ? `${params.why}` : 'the decision is not stated' },
      {
        fact: 'drawn',
        text: Number.isFinite(params.drawn_px)
          ? `the page as drawn: ${params.drawn_px} px, ${Math.round((params.drawn_share ?? 0) * 100)}% of its room${drawn ? ` (${drawn.used_px} px of ${drawn.capacity_px} px, ${Math.round((drawn.share ?? 0) * 100)}% measured)` : ''}`
          : 'the page as drawn is not stated'
      }
    ]
  };
}

/** The plan's numbers for one page, as this report uses them. */
function fillOf(plan, page) {
  const contentH = Number(plan.geometry?.content_h);
  const reserve = Number(page.reserve_px ?? plan.geometry?.reserve?.[page.role ?? 'reading']);
  const columns = Number(page.grid?.columns);
  const used = Number(page.used_px);
  if (!Number.isFinite(contentH) || !Number.isFinite(reserve) || !Number.isFinite(columns) ||
      columns < 1 || !Number.isFinite(used)) return null;
  const capacity = Math.max(1, contentH - reserve) * columns;
  return {
    used_px: Math.round(used * 10) / 10,
    capacity_px: Math.round(capacity * 10) / 10,
    free_px: Math.round((capacity - used) * 10) / 10,
    share: capacity > 0 ? Math.round((used / capacity) * 100) / 100 : null
  };
}

/** What the page spends, said in the four words a reviewer uses. */
function movementOf(page, { opens, continues, device }) {
  if (page.role === 'close') return { movement: 'close', why: 'the edition\'s close page' };
  if (GESTURES.has(page.role)) return { movement: 'showcase', why: `the page is a ${page.role}` };
  if (opens && (device || page.role === 'front')) {
    return {
      movement: 'showcase',
      why: `the page opens ${page.role === 'front' ? 'the paper' : 'a piece'}${device ? ' with a device' : ''}`
    };
  }
  if (continues) return { movement: 'deeper', why: 'the page continues a piece' };
  return { movement: 'quiet', why: 'the page carries attention rather than spending it' };
}

/**
 * The report.
 *
 * `observations` is what the browser measured, one row per page it could see:
 * `{ page, label, column_lines, drawn_columns, continued_on_next_page, heads }`. A page the
 * browser could not measure is `incomplete` here, and stays `incomplete` in the asks below.
 */
export function editorialReport(plan, options = {}) {
  const observations = options.observations ?? [];
  const seen = new Map(observations.map((one) => [one.page, one]));
  const lead = leadItem(plan);
  // The last page each item draws on: a story's own last page is where it may legitimately end short.
  const lastPageOfItem = new Map();
  (plan.pages ?? []).forEach((page, index) => lastPageOfItem.set(itemOf(page, lead), index + 1));
  const firstPageOfItem = new Map();
  (plan.pages ?? []).forEach((page, index) => {
    if (!firstPageOfItem.has(itemOf(page, lead))) firstPageOfItem.set(itemOf(page, lead), index + 1);
  });
  const pages = (plan.pages ?? []).map((page, index) => {
    const number = index + 1;
    const label = labelOf(plan, index);
    const scope = `page ${number} of ${options.name ?? plan.label ?? 'the plan'}${options.shape ? ` ${options.shape}` : ''}`;
    const rows = bodyRows(page);
    const titles = (page.regions ?? [])
      .map((region) => (region.blocks?.title ?? '').trim())
      .filter(Boolean);
    const device = Boolean((page.pictures ?? []).length || (page.regions ?? []).some((region) => region.pull_quote) ||
      (page.regions ?? []).some((region) => region.role === 'stat'));
    const opens = page.jump_in == null && rows.length > 0;
    const continues = !opens && rows.length > 0;
    const fill = fillOf(plan, page);
    const seen_here = seen.get(number) ?? null;
    const missing = seen_here?.missing === true;
    const measured = Boolean(seen_here) && !missing;
    const movement = movementOf(page, { opens, continues, device });
    const later = (plan.pages ?? []).length - number;
    const lastOfItem = lastPageOfItem.get(page.item ?? lead) === number;

    // A hole is a stop with room left *and* material after it that could have filled the room.
    // The story's own last page is not a hole: a paper ends a piece where the piece ends.
    let hole = null;
    if (fill && fill.share !== null && fill.share < 1) {
      const shortfall = fill.free_px;
      const columnLines = seen_here?.column_lines ?? null;
      const tailGap = Array.isArray(columnLines) && columnLines.length === 2 && columnLines[0] >= 8 && columnLines[1] <= 3;
      if ((continues && !lastOfItem && shortfall >= 2 * Number(plan.geometry?.line_px ?? 22)) || tailGap) {
        hole = {
          free_px: fill.free_px,
          column_lines: columnLines,
          following_pages: later,
          note: tailGap
            ? `the story continues into the next page, but the right column stops at ${columnLines[1]} line(s) after ${columnLines[0]}; check whether suitable material fits`
            : `the page stops ${fill.free_px} px short of its room (${Math.round(fill.share * 100)}% used) and ${later} page(s) follow: check whether following material belonged here`
        };
      }
    }
    // A page that starts a new passage inside an item, and whose mark the drawing does not print.
    const passage = measured && page.jump_in == null && rows.length > 0 && firstPageOfItem.get(page.item ?? lead) !== number
      ? {
          title: titles[0] ?? ((page.segment?.title ?? '').trim() || null),
          drawn: seen_here ? (seen_here.heads ?? []).length > 0 : null,
          note: seen_here
            ? `a new passage starts on this page (“${(titles[0] ?? page.segment?.title ?? '').trim()}”) and the sheet draws ${(seen_here.heads ?? []).length > 0 ? 'a head' : 'no head'}`
            : 'a new passage starts on this page; the browser did not measure it'
        }
      : null;
    const stated = page.reason?.code && !['break.paragraph-continued'].includes(page.reason.code)
      ? page.reason.code
      : null;
    const short = page.role !== 'close' && fill && fill.share !== null && fill.share < SHORT_SHARE
      ? { stated: Boolean(stated || (page.note ?? '').trim()), code: stated, note: (page.note ?? '').trim() || null }
      : null;

    return {
      scope,
      page: number,
      label,
      role: page.role ?? null,
      item: page.item ?? lead,
      movement: movement.movement,
      movement_why: movement.why,
      fill,
      opens: opens
        ? { title: titles[0] ?? ((page.segment?.title ?? '').trim() || null), segment: page.segment?.title ?? null }
        : null,
      continuation: continues
        ? { from_page: page.jump_in ?? null, of: page.segment ? `${page.segment.start}-${page.segment.end}` : null }
        : null,
      hole,
      passage,
      short,
      refused_opening: refusalOf(page),
      measured,
      missing,
      note: measured ? null : missing ? 'the reader drew no sheet for this page' : 'the browser returned no measurement for this page'
    };
  });

  const opening = pages.find((one) => one.opens) ?? null;
  const opening_invites = !opening
    ? { answer: 'incomplete', sentence: 'no page in this plan states that it opens a piece' }
    : !opening.fill
      ? { answer: 'incomplete', sentence: `${opening.scope} could not be measured` }
      : {
          answer: opening.opens.title && (opening.movement === 'showcase' || opening.fill.share >= 0.5)
            ? 'invites'
            : 'does not invite',
          sentence: `${opening.label} opens ${opening.opens.title ? `“${opening.opens.title}”` : 'an unnamed piece'} and uses ${Math.round((opening.fill.share ?? 0) * 100)}% of its room; ${opening.movement_why}.`
        };

  const continuations = pages.filter((one) => one.continuation);
  const gaps = continuations.filter((one) => one.hole);
  const unmeasured = pages.filter((one) => !one.measured && (one.continuation || one.role === 'reading'));
  // An unmeasured page outranks a gap: the plan's own numbers are not the page, and a report that
  // answered from them alone would be certifying a drawing it never saw.
  const continuation_reads_as_immersion = continuations.length === 0
    ? { answer: 'incomplete', sentence: 'the plan states no continuation page, so there is no immersion to judge' }
    : unmeasured.length
      ? {
          answer: 'incomplete',
          sentence: `${unmeasured.length} continuation page(s) were not measured (${unmeasured.map((one) => one.label).join(', ')})${gaps.length ? `; on the plan's own numbers ${gaps[0].scope} stops with room left` : ''}.`
        }
      : gaps.length
        ? {
            answer: 'a gap',
            sentence: `${gaps.map((one) => one.scope).join(', ')} continue(s) a piece and stop(s) with room left; ${gaps[0].hole.note}`
          }
        : {
            answer: 'immersion',
            sentence: `${continuations.length} continuation page(s) run to their room; ${continuations.map((one) => one.label).join(', ')}.`
          };

  const same = [];
  for (let at = 1; at < pages.length; at += 1) {
    const before = pages[at - 1];
    const now = pages[at];
    if (before.item === now.item && before.movement === now.movement && !now.opens &&
        before.movement === 'deeper') {
      same.push(`${now.scope} and the page before it carry the same story the same way with no new head`);
    }
  }
  const same_chunk = same.length
    ? { answer: 'yes', sentence: `${same.slice(0, 3).join('; ')}${same.length > 3 ? `; and ${same.length - 3} more page(s) like them` : ''}` }
    : { answer: 'no', sentence: 'no two consecutive pages carry one story in the same shape with no new head' };

  const last = pages[pages.length - 1] ?? null;
  const close = pages.find((one) => one.role === 'close') ?? null;
  const before = pages[pages.length - 2] ?? null;
  const edition_ends = !close
    ? { answer: 'no', sentence: `the edition stops at ${last?.label ?? 'no page'} with no close page: nothing states that the paper ended` }
    : close.missing
      ? { answer: 'no', sentence: `${close.label} is the plan's close page and the reader draws no sheet for it: the edition stops at ${before?.label ?? 'the page before it'}` }
      : !close.measured
      ? { answer: 'incomplete', sentence: `${close.scope} is the close page and the browser did not measure it` }
      : { answer: 'yes', sentence: `${close.label} is the close page; the edition ends on ${close.label} after ${pages.length - 1} page(s).` };

  return {
    note: 'Editorial only. This half reports; it never fails a build and never returns a pass.',
    movement_rule: 'close: the close page; showcase: a gesture role, or a page that opens a piece with a device (or the paper); deeper: a page that continues a piece; quiet: anything else',
    short_rule: `a page drawing under ${Math.round(SHORT_SHARE * 100)}% of its room is short, and is a stated choice only when the plan records a reason on the page`,
    pages,
    asks: {
      opening_invites,
      openings_declined: pages.some((one) => one.refused_opening)
        ? {
            answer: `${pages.filter((one) => one.refused_opening).length} refused`,
            sentence: pages
              .filter((one) => one.refused_opening)
              .map((one) => `${one.scope}: ${one.refused_opening.lines.map((line) => line.text).join('; ')}.`)
              .join(' ')
          }
        : {
            answer: 'none',
            sentence: 'no page refused an opening: every short page is the last page of its own piece, and nothing was offered to it'
          },
      continuation_reads_as_immersion,
      same_chunk,
      edition_ends
    },
    held: (plan.held ?? []).map((row) => ({ item: row.item, title: row.title, code: row.reason?.code ?? null })),
    briefs: (plan.pages ?? []).flatMap((page) =>
      (page.briefs ?? []).map((row) => ({ item: row.item, title: row.title, page: page.number }))
    ),
    cannot_see: [
      'whether the words on a page are the right words',
      'whether a head is the right size for its story',
      'whether a picture belongs with the story it sits in',
      'type colour, kerning and rules at contact-sheet scale',
      'whether a page that fills its room reads well'
    ]
  };
}
