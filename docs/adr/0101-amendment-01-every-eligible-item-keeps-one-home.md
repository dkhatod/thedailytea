# ADR-0101 amendment 01: every eligible item keeps one home, and hidden winners go to More

- **Status:** accepted in policy by the owner (final ballot, 20 December 2026); recorded for PR
  #129 by the contracts lane. Review of this wording is separate from the owner policy decision.
- **Date:** 2026-12-20
- **Deciders:** owner (final ballot, 20 December 2026)
- **Related:** ADR-0101, ADR-0088 amendments 10, 11, 19, ADR-0092, ADR-0100, ADR-0110,
  ADR-0138, ADR-0102 amendment 01
- **Doc tier:** `gated` (`docs/`, `backend/app/curated/`; `harness/harness.toml`)
- **Baseline references:** lane base `9b62c56b7`; Astra's doc-map line references were read at
  preview `b3e8f25b0`. Line drift is rechecked at integration; this record cites owners, not a
  fixed line.

## Context

The owner ballot of 20 December 2026 settled the coverage, routing and body rules for #129.
ADR-0101 recorded More as a bounded back page with terminal per-source, per-desk and total caps;
ADR-0100 §2 rule 5 and ADR-0138 decision 2 send a hidden section's items to the fallback desk;
ADR-0088 amendment 10 keeps older story-first wording; ADR-0110 treats a grouped source line as
enough for title-only rows. Those clauses no longer state the contract. This amendment records
the settled policy, labels the superseded clauses at their sources and keeps every historical
record and the guarantees that still stand.

Scope: composition engine architecture and #129 only. App-wide bloat and reuse cleanup is a
separate PR. References from the scouts remain DRAFT until the owner's final review and are not
cited as engine rules here. No product code is changed by this documentation lane.

## 1. One primary home for every eligible item

In each frame, every eligible new item has **exactly one primary home**: a selected body
placement (including a promoted band) or More. More is the unbounded, measured residual of the
edition, not a duplicate-all index. No cross-source story or event synthesis is in this PR.

- Eligibility, user exclusions and mutes are upstream of placement. Hiding a section is not
  exclusion; an excluded or muted item has no home, including More.
- Continuations, cross-references, indexes and More continuation rows are **typed references**
  (explicit labelled pointers), not extra selections, second homes or second prints. A feature's
  unprinted continuation is a separate promise, not a second item.
- A source heading may organise individually identifiable, openable rows. It never replaces the
  rows with a count. Prefer individual rows for this PR. A grouping hint may affect presentation
  only when every member remains identifiable and individually actionable.
- Same-series episodes or versions keep a visible discriminator from supported facts (episode,
  season, date, edition or version). Never deduplicate by title or summary, and never silently
  skip by `series_id`.
- More continues by measured capacity until its residual is exhausted. A finite page capacity
  may continue the back on another page; it never drops a row for a count cap, and no empty tail
  page is left.

### Superseded in ADR-0101

The terminal caps in ADR-0101 §1 (per-source 4, per-desk 5 sources, the 34-row cap
(`ROWS_ONE_PAGE`) and grouped-at-five (`GROUP_MIN_TITLES`)) and the grouped-at-five
alternative no longer discharge an eligible item's debt. `more.curated_out` with a `cause` of
`over_source`, `over_sources`, `over_page` or `grouped` **cannot** be the reason an eligible
item has no home; those causes are retired as omission rules and kept only for decoding old
editions and reasons. The fixed-back premise, the rejection of one row per leftover and the old
cap oracle cease to govern. A measured page still has finite capacity.

A historical `more.curated_out` finding is not evidence of absence from the issue: it can
describe a retired phase, a cut continuation or a superseded cap. A missing fact needs a visible
failure and a structured reason, never a silent pass.

### Preserved from ADR-0101 and ADR-0088

Keep deterministic selection identity, desk/source grouping and stable ordering, no empty back,
measured continuation on both frames, and the back's real counts, foot cue and one ending
(ADR-0101 §2). Keep missing/unstated facts stated with reasons and the keyed ledger (§3), and
the colophon, keyed numbers and sitting exemption (§§4–6). Keep body selection limits distinct
from More membership. Keep one PagePlan and ownership before More (ADR-0088 amendment 19): the
paper does not fill a sitting with briefs to satisfy a quota.

The measured title cap stays: `more.row.title_max_lines` (4 lines) truncates a title with an
ellipsis reported as `fitted.ellipsis` and counted in the colophon as **TITLES CUT**. It is a
layout constraint on a row, not an omission rule.

### Proof obligations before "implemented"

These are obligations for the coverage and acceptance work, not claims of this lane:

- Freeze eligibility independently of the page selector. Per frame reconcile actual primary
  body/band placements and final More against that set: disjoint, each eligible item once,
  union equals eligibility, every hidden winner in More and absent from all promotion surfaces.
- Check duplicates, identifiable linked targets (including same-series different episodes),
  counts after promotions, continuation and ending references, zero empty tail pages, uncharged
  back and large-source runtime.
- A findings total, `rids` or an `item_id` alone is not a reader test. Open the real target and
  keyboard path in the interactive reader, not only a PNG. Validate every promised continuation
  separately.
- Distinct episodes/versions print a visible discriminator from supported facts; if the facts
  cannot distinguish them, record the data gap and never invent a discriminator.

## 2. Source assignment, hidden sections and exclusions

Apply user exclusions and mutes first: an excluded or muted item has no home, including More.
Hiding a section is distinct from exclusion and mute. The routing precedence for an item in the
pool is:

| step | condition | destination and reason |
|---|---|---|
| 1 | An explicit stated source desk is open (exists, not reader-hidden, and enabled—not an unopened opt-in) | Stated desk wins even over a matching hidden topic; `desk.stated` |
| 2 | An explicit stated source desk is explicitly hidden (exists, reader-hidden, not fallback) | More only, even when an open desk matches or the hidden desk claims nothing; `desk.hidden` with `{desk: stated, into: "more"}` |
| 3 | Otherwise compare applicable claims before visibility | A hidden winning claim (hidden claim outranks the open claim, or no open claim) goes to More only, never promoted to the next open claim, lead, feature, band or other surface; `desk.hidden` with `{desk: hidden_winner, into: "more"}` |
| 4 | The open winner outranks or ties a hidden claim | The open winner stays eligible with its normal claim reason; a hidden loser does not veto an open winner and emits no `desk.hidden` |
| 5 | Never-enabled opt-in, stale or unknown stated desk | An unopened opt-in desk claims nothing and a stated mapping does not open it; it falls through like an unknown stated desk (`desk.fallback` with `stated`), then to an open claim or More |

Keep `desk.hidden` with the actual hidden owner and the fallback destination, and verify final
More membership independently of the reason. Keep the fallback desk non-hideable, the reader's
outline order, user scoping, old editions and structured reasons (ADR-0138). No new preference
or precedence system is added, and split routing is not promised.

### Superseded

- **ADR-0100 §2 rule 5:** “They do not fall to More” is superseded. An eligible item whose winning
  destination is explicitly hidden goes strictly to More; it is not rescued by another desk or
  promoted to the next open claim or featured placement. Keep the non-hideable fallback, outline
  order, user scope, old editions and structured reasons.
- **ADR-0138 decision 2:** “items fall to the fallback desk” as an unopened opt-in desk's do is
  superseded for a reader-hidden winner: the destination is More only. An unopened opt-in desk is
  not a reader-hidden desk; its material falls through as before.
- **ADR-0110 decision 4:** one keyed source line is no longer sufficient representation. Prefer
  individual rows. A grouping hint may affect presentation only if every member remains
  identifiable and individually actionable. Keep source-declared behaviour and the adapter
  boundary; this is no grant to remove `group_rows` or persisted facts—prove an actual use or
  list for separate review.
- **ADR-0088 amendment 19, Consequences:** strike only the sentence re-ratifying More caps. Keep
  one PagePlan, ownership before More and no filling a sitting to satisfy a quota.

## 3. Body forms, briefs and previews

No blanket expiry of briefing or row forms. Compulsory generic follow-on preview walls end.
Eligible briefs may support a designed lead as a choice; they are never the mechanism that proves
completeness. A booking ceiling (how many a page holds) is not a quota (how many must print).

For this PR only “From More” gap bands are allowed as previews in the body. Stills/plate and a
genuine text-run opener return later by design, under ADR-0102 amendment 01. Keep timing, order,
source wording, agenda/listing/wire and designed showcase uses; verify that a mixed desk can
complete without a wall and that a legitimate schedule still works.

### Clarified in ADR-0088 amendment 10

The existing desk/source order from ADR-0101 (group by desk in edition order, then by source,
then stably) governs; the older story-first wording for More does not override it, and no
cross-source story/event synthesis is introduced here. “More may take two pages” is not a
maximum: More is unbounded and continues until exhausted. Distinguish front caps (how many
members a front may print) from More membership. Keep the cited story relationships, every
member's own identity and headline, source continuation labels and valid ALSO links; do not
reopen the full-text back policy (amendment 10 §2).

### Clarified in ADR-0092 and ADR-0100 §3

Briefing and row formats remain available; neither is compulsory. ADR-0092 decision 4 states
formats as style templates and decision 8 states an empty desk prints one line. ADR-0100 §3's
form-driven size rules stand; no record states a quota or a cap field. A desk completes when its
eligible material is placed, not when it manufactures a preview wall.

## 4. Bodies that stand and clauses that move

| Source clause | Effect of this amendment |
|---|---|
| ADR-0101 §1 caps and alternatives; §3 `more.curated_out` caps; old cap-specific tests | Superseded by residual More; replace the cap test with a stronger completeness + truthful-count test on the same adversarial source; keep §2, §3 facts/ledger, §§4–6 |
| ADR-0101 §3 `more.curated_out` decoding | Historical reasons stay decodable; they are not admission rules |
| ADR-0088 amendment 19, Consequences | The More-cap re-ratification sentence is struck; the rest stands |
| ADR-0088 amendment 10 §2, §4, §6b.1, §6d | Desk/source order wins over story-first wording; unbounded More; front caps distinct; no synthesis now; keep relationships and sources |
| ADR-0100 §2 rule 5; §3 | Hidden winner strictly to More; briefs optional supporting choice, never proof of completeness |
| ADR-0138 decision 2 | Hidden winner strictly to More; unopened opt-in remains distinct |
| ADR-0092 decision 3, 4, 8 | Desk claims/source assignment precedence clarified; briefing/row forms not expired; empty desk line stands |
| ADR-0110 decision 4 | Grouping only if every member is identifiable and actionable; prefer individual rows; adapter boundary stands |
| ADR-0102 §6 and ADR-0088 amendment 11 §2–§3 | Pacing Option A is recorded in ADR-0102 amendment 01 |

## Open handoffs

The routing lane owns `backend/app/curated/editor/desks.py` and
`backend/tests/test_reader_desk_choices.py` and asserts the destination and reasons above
through the final issue. The coverage lane owns `flow/book.py`, `flow/more_entries.py`,
`flow/more_held.py`, `flow/furniture/more.py` and the band transfer, and reconciles all frames.
The body and folio lane owns `editor/brief_stop.py`, `flow/deskflow.py`,
`flow/section_exhibits.py` and the folio path. This lane changes no product code and claims no
test pass.
