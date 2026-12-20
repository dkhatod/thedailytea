# ADR-0102 amendment 01: a rest stands on its own material

- **Status:** accepted in policy by the owner (final ballot, 20 December 2026; Option A);
  recorded for PR #129 by the contracts lane. Review of this wording is separate from the owner
  policy decision.
- **Date:** 2026-12-20
- **Deciders:** owner (final ballot, 20 December 2026)
- **Related:** ADR-0102, ADR-0088 amendment 11, ADR-0088 amendment 10, ADR-0101 amendment 01,
  ADR-0121
- **Doc tier:** `gated` (`docs/`, `backend/app/curated/`; `harness/harness.toml`)
- **Baseline references:** lane base `9b62c56b7`; doc-map line references from preview
  `b3e8f25b0`; recheck drift at integration.

## Context

ADR-0102 §6 and ADR-0088 amendment 11 §2/§2c/§3 allowed a quote block inside the pull-quote
window as a printable form for a page of air, and ADR-0102 described a mandatory compensating
opener when a still or quote was absent. The owner settled **Option A** for #129 on 20 December
2026: the quote-only rest/page is removed for this PR, including the live quote page. A rest is
a break between printed pieces, not a slot to fill. This amendment records that policy, labels
the superseded clauses and preserves the rest of the pacing contract. No product code changes in
this documentation lane.

## 1. Option A for #129

Remove quote-only rest selection and the quote-only rest/page from new composition, including
the live quote page. Do not relocate it, relabel it, or manufacture a replacement opener.

Keep a qualifying still/plate and a genuine text-run opener at its own seam (ADR-0102 §6:
at least two full articles and at least 2,600 printed words). Revisit designed air pages after
#129. This does **not** delete quotations within stories, unrelated `quote_spread` forms,
old-edition rendering or historical reasons.

For this PR, only “From More” gap bands are allowed as previews in the body. Stills/plate and a
genuine text-run opener return later by design; no standalone air page prints in the body now.

## 2. Eligibility, the seam and refusals

- **Superseded eligibility:** a quote block in the pull-quote window is no longer a printable
  form for a rest. Any mandatory compensating opener is also superseded.
- **Qualifying forms:** a still/plate from the run itself, and a genuine text-run opener at its
  own logical seam. The text-run opener moves the next article's own head exactly once and the
  article's body follows with no second head.
- **Frame-local veto at the same seam:** decide the rest after body selection, on the actual
  printed sequence. Inspect actual printed neighbours, not bookings or More. Without qualifying
  art or a genuine text run, decline and record the refusal; never install a substitute opener
  earlier in the paper.
- **Cut-tail quote vetoed:** reject a quotation from a block beyond the visible piece in that
  frame. A quote is not evidence of a printed piece that the frame does not show.
- **Drawing and restraint:** centred art on the page measure, credited and source-connected
  still, no inherited head, no duplicate moved head, no trial-state leak. Preserve GAP-77's
  no-name evidence for a whole-sheet/rest page (a rest page keeps no inherited name).
- **Kept limits:** existing density thresholds for applicable rests, one edition-level
  intention, at most one rest per edition, never first or last, numeric `before`/`after`, no
  running head, centred art, no duplicate moved head, no trial leaks, and commerce/print
  restrictions from ADR-0102 §§1–5.
- **Owner decision boundary:** new pacing thresholds or a broader cross-frame policy remain
  for the owner (tier O).

## 3. Proof after body reflow

Inspect the actual printed neighbours of the reflowed body, not page numbers alone. Disabling
quotes alone previously relocated an opener to A4 p16 with 760 px slack, so prove the seam and
content: quote page gone, no displaced compensation opener, no-art refusal, eligible still/plate,
genuine text-run opener at its own seam with one head and one body, no duplicate head, no leaked
trial state, and preserved ordinary quotes and old-edition rendering.

## 4. Clauses superseded or clarified

| Source clause | Effect of this amendment |
|---|---|
| ADR-0102 §6 “One page of air, when a printable form exists”; reasons and alternatives about quote-only and mandatory compensating openers; tests from the quote-only/compensating cases | Quote-only eligibility and mandatory compensating opener superseded; stills/plate and genuine text-run opener, frame-local veto, cut-tail quote refusal and the proof above govern |
| ADR-0102 §§1–5 | Preserved: long-read pacing, one-frame head plate, in-place pull-quotes, subhead air and caption collapse |
| ADR-0088 amendment 11 §2 table (`breathing_page` row), §2c, §3 | A breathing page's printable forms exclude a lone quote block for #129; still/plate and genuine text-run opener remain; the one-move-per-edition record and print switch stand |
| ADR-0088 amendment 11 §6 (`art.breath_alone` and related critic checks) | Kept: at most one rest, never cover/contents/last page, no body text on a rest; the quote-only variant is no longer eligible |
| ADR-0101 amendment 01 | Same owner ballot: only From More gap bands allowed as previews in the body for this PR |
