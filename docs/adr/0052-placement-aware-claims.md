# ADR-0052: Placement-aware full-story claims

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted — algorithm and seam review pending; not authority to implement
- **Date:** 2026-11-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0164, ADR-0045, ADR-0047, ADR-0050 (proposed), ADR-0051

## Context

Selection currently claims a full story before the paper is solved. A real
Postgres fixture shows that a story can fail to start on the front page but fit
in a later eligible section. The provisional claim prevents that opportunity.

The solver already carries a winning page state from section to section, but
selection is complete before it starts. Its alternate front-page furniture
passes, deferred `overflow: continue` fragments, and Contents references to
later sections mean a one-way incremental walk cannot simply commit each claim.
The existing cuts API exposes every cut as a left-out entry.

## Proposed decision

**Confirmed implementation, first form (2026-11-07).** The owner confirmed a narrow
form and it is implemented; the wider questions below stay open.

- A claim comes from **placement**, not selection. After the solve, a story whose
  claimant shed it **for space** (`params.reason` of `"budget"` or `"front_page"`)
  is offered to the **first later section** whose feed reaches it.
- It prints **after** that section's own stories, so recovery never displaces the
  section's own coverage, and the budget is charged normally by the solver.
- **One** extra whole-paper solve, never a chain: a refusal there is final, so
  recovery is not transitive. Bounded, deterministic, and it cannot print a story
  twice, because the second solve leaves every earlier section's blocks untouched.
- A story that printed anywhere is not on the Left out page and **is** marked seen.
- No new reason code: the existing `cut_moved_for_space` and
  `cut_claimed_by_section` carry the meaning. The reader sees no hand-back marker.
- A hand-back that would push the paper past `EDITION_PAGES_MAX` is refused; the
  paper keeps the plan it had.

Not covered by this first form: height cuts (`"height"`), caps, a hand-back
requested by an earlier attempt of the *same* section, and recovery past one
section.

The owner confirmed these outcome rules:

- In the deterministically chosen paper, earlier sections get the first
  opportunity and a full story's claim depends on actual placement. Do not
  search every alternative valid paper for a hypothetical earlier placement.
  Apply the conflict rule to the same item and to distinct items with the same
  canonical URL. With no canonical URL, use item identity. Source selection
  determines eligibility, not section priority.
- Give an eligible later section an opportunity after an unprinted geometry
  failure, including a fully retracted story. Preserve intentional caps and
  section budgets. Do not convert the hard page-ceiling failure into a cut.
- Do not show a printed story as Left out or claim it printed in the wrong
  section. If an earlier failed attempt cannot be retained without a false cut,
  prefer a structured reason on the final placement, subject to reason-contract
  and consumer review.
- Preserve existing repeat behavior and the intentional teaser and Contents
  reference exceptions. Do not change published editions or item versions.

The owner asked to investigate incremental placement, including bounded hybrid
reconciliation. **No algorithm is approved.** A potential hybrid would carry
claims within each furniture pass, defer decisions for overflow fragments, and
reconcile when a deferred attempt fails. However, Contents entries are chosen
before the walk and their title-dependent heights affect that walk. Existing
code drops a pointer whose story never prints and leaves its reserved rows
spare; that does not by itself add a missing pointer to a newly placed story.
A sound design must show how it reaches a consistent result without silently
changing this contract or looping between different sets of entries.

One candidate is a separate claim ledger for each furniture pass. Process
sections in order, committing non-deferred full placements; reserve claims for
`continue` fragments until the back-of-paper walk finishes. If a deferred
fragment has a recoverable geometry failure, forbid that item-version/section
pair in that pass and replay it. A strictly growing set of failed pairs bounds
such replays by the finite eligible pairs plus one per furniture pass; it is
conservative because a pair is not reconsidered if other pagination changes.
The page-ceiling error remains a whole-composition failure. This bound does not
solve the Contents dependency: recomputing pointers may change geometry and
cycle, while freezing the original pointers can omit a newly placed story.
Neither choice is approved, and the candidate has not been proved correct.

A solver-level experiment compares two conditional inputs for the same
250-word story: without a Contents pointer, the front placement uses the
`stack` arrangement; with a pointer and a later-section copy, the solver selects
`lead_side`, cuts the front attempt and places the story later. Both pointer
sets describe their own placements. This is not a service fixture and does not
prove both outcomes are reachable from the same compose input, nor that pointer
height alone causes the change. The owner clarified that priority applies
within the deterministically chosen paper, not across every alternate paper.
A design must bound its work and define how it selects a valid result.

The owner chose to preserve exact Contents selection and prefers dynamic,
content-dependent composition. A fixed maximum-space Contents reservation is
not the default direction. If a bounded design cannot prove the agreed behavior,
stop for review rather than silently omit entries or change the Contents contract.

A candidate for investigation is to snapshot ordered Contents entries, walk
sections with a claim ledger, complete deferred fragments, recompute entries,
and compare the ordered snapshots. If they differ, reconcile and repeat; keep
furniture alternatives and their ledgers separate. Do not write edition or seen
rows until the winning paper is complete. Existing Contents semantics select
entries from the named sections before the solve and remove pointers to stories
that did not print; they do not automatically refill vacated entries. Any
candidate must preserve that distinction unless the owner approves a change.

The owner prefers a clear, atomic composition failure if a genuine reconciliation
cycle is detected without a verified consistent paper. Do not claim that no
valid paper exists merely because one strategy cycled. Preserve the separate
page-ceiling error; write no edition or seen state. The new failure contract is
subject to review. No arbitrary numerical retry ceiling is approved.

This is not yet an algorithm: an unchanged snapshot must also agree with the
actual selected and placed stories and with released claims. An exclusion based
on an earlier failed layout may itself violate first opportunity in the final
layout. Cycle detection does not establish practical runtime or bound state
storage; a complete state fingerprint, determinism proof, and realistic work
bound remain open. No alternate Contents semantics is approved. The owner also
chose to store the structured attempt reason and test the existing API, while
deferring reader-facing display. The frontend carries placement reasons in its
layout model but does not show them; a stored reason alone is not a visible
explanation.

### Narrow solver-backed reconciliation probe

`backend/tests/test_dk0164_reconciliation_probe.py` models one story and one
Boolean: whether to offer it in a later section and include it in Contents.
The front always attempts the story. After each real solver call, the next bit
is true exactly when that story did not print in the front. This is a toy
transition, not the service selection algorithm or a proposed production design.

For the conditional 250-word Contents inputs above, starting false stabilizes
in one solve with the full story on the front; starting true stabilizes in one
solve with the Contents pointer and full story later. These are different
fixed points in this restricted model, not proof that both are reachable from
one service input. The owner has not required searching all hypothetical papers;
the production approach still needs a deterministic starting state and a
verified result, not an arbitrary initial guess.

Without Contents, adding a short front story yields a two-solve sequence
(false, true): the short story prints on the front and the long story later.
For a 350-word input the same two-state sequence stabilizes with **no full
placement at all**. A stable later *offer* is therefore not evidence of a
claim, a printed story, valid final Contents, or seen state. The probe does not
validate cuts, deferred fragments, furniture choices, persistence, or the
service's cleanup rules. Two Boolean states bound only this toy model, not the
real algorithm.

A serial 164-call exploratory sweep timed out after 120 seconds without
reporting completed results. A subsequent bounded sweep isolated a conditional
330-word input whose solve exceeded two seconds. Instrumentation stopped it
safely after four identical page-opening attempts: the first later-section unit
needed 38 rows, its empty section-opening page had 37 available, and the general
page maximum was 39. `_place_story` attempted `new_page()` repeatedly without
changing the paper state. A monkeypatched characterization test detects the
repeated state without hanging. A separate Postgres-backed service probe with
a short front story and a 280-word later story reached repeated `new_page()`
calls with the same paper in the same caller frame. A guard interrupts the
loop; after the injected exception, no edition or seen rows exist. That guard
is a diagnostic, not a production failure policy. These probes expose a
service-reachable progress defect, not a benchmark showing that Python needs
replacement. Resolve the page-opening policy through its existing contract and
seam-review process before relying on reconciliation work bounds. A native
implementation alone would not resolve the repeated state.

The latest focused suite passed 25 solver and service characterization tests,
and Ruff check and format passed on the eight selected probe files. These characterize current behavior,
including known defects; passing them does not mean those defects are fixed.
Representative scale and adversarial cost remain unmeasured.

Further characterization found two related but distinct cases. An all-cut first
section already leaves the next printed section on B1 under unmodified `solve()`;
the experimental empty-section rollback produces A1 in that small case.
Separately, a video tile with an oversized channel subtitle can repeat an
unchanged page indefinitely in both `place()` and `solve()`. The channel was
converted by the normal video facets adapter. A schema-3 Postgres-backed service
fixture also reaches the same tile loop; its guard stops the probe before any
edition or seen row is written. Also, a row entry can receive
`cut_unplaceable` on an opening page even though the same row, at the same
width, prints on B2 after a short entry. Thus a retry of an unchanged opening
page does not prove a unit could never fit on any page. See
`backend/tests/test_dk0164_tile_probe.py`, `test_dk0164_entry_probe.py`, and
`test_dk0164_quiet_probe.py`. These tests describe current behavior, not the
desired result. Any broader tile fix must account for a grid's shared maximum
caption height; simply cutting every tile when one is oversized could discard
otherwise printable content. The owner chose to address both the story-opening and tile hangs in the same
safety phase, while avoiding loss of otherwise printable neighboring tiles. The
exact tile recovery and reason policy still need review before implementation.

A second test-only experiment retries a complete one-block solve after removing
the longest-caption tile on a guarded stall. It preserved the ordinary tile
when one or two extreme captions blocked the shared row; a normal three-tile
control needed one solve and no removals. It stopped after at most one solve per
input tile in these fixtures. This is **not** a production algorithm: it does
not attach cuts, preserve selection claims or handle other blocks and section
state, and deleting an item can change the grid's common aspect. Its greedy
choice fails a concrete counterexample: with equally short captions, one tile's
extremely tall art sets the common aspect, but the caption-only tie-break removes
the healthy tile first and ultimately removes both; the healthy tile prints on
its own. The oversized-art case also reaches the guarded service loop. Reject
this caption-only recovery. Neither removal order nor the fact that an item was
removed proves it could never fit under a different arrangement. See
`harness-local/tmp/dk0164-tile-experiment.py`. A tiny exhaustive oracle in the
same script keeps the healthy tile in the extreme-art and two-oversized-caption
fixtures. It searches subsets in descending size, preserving earlier items on
ties, and is useful as a test oracle only. It can require `2^n - 1` whole
solves, so it is not a practical production work bound. Its guard interrupts a
candidate on a stall; it does not prove that all alternate whole-paper candidates
would fail. A production design still needs a bounded local rule, truthful
reasons, and comparisons against independent small cases.

A separate **fixed-geometry subset experiment** groups tiles by their actual
picture aspect. For each possible common aspect, it discards tiles whose own
caption and that aspect exceed the available row budget. It then keeps as many
remaining tiles as possible while preserving the existing modal-aspect and
first-occurrence tie rules. It selects the largest set and keeps earlier items
on ties. Its result matched a brute-force subset oracle for 2,400 deterministic
synthetic cases of up to eight tiles, including missing and extreme art. The
straightforward implementation has up to cubic grouping work and repeated text
measurements; a single run with 200 distinct aspects and short captions took
about 0.8 seconds locally. This is a data point, not a production performance
bound. A guarded fixed-span `place()` run retained every selected tile in 100
synthetic six-tile subsets, using one front-only block and no page allowance.
This checks the real renderer under a narrow configuration, not the whole
service. See `harness-local/tmp/dk0164-tile-subset-experiment.py`.

The owner selected the recovery objective for a fixed grid: keep the largest
printable set, favor earlier-ranked items when set sizes tie, and recalculate
the uniform common aspect from surviving tiles. The owner confirmed these
outcomes, not an implementation or a new global page-search requirement.

A guarded sample also checked when this recovery would run: among 150
synthetic fixed-span layouts with varied captions, aspects, masthead, preceding
section, block heights and page budgets, 145 stalled and five completed. In all
145 stalled cases, the current grid had printed zero tiles. This supports—but
does not prove—the invariant needed to recalculate its common aspect without
changing tiles already printed. See `harness-local/tmp/dk0164-tile-stall-experiment.py`.

This subset problem fixes one width and one row budget. It does not decide
which section or candidate should win, when to invoke recovery, how to report
cuts, or how to handle page and section accounting, overflow, Contents and
writes. Nor does
small-case agreement prove correctness for all inputs. It is evidence that a
bounded local approach deserves investigation, **not** an implementation-ready
recovery rule or approval to change the grid contract.

### Candidate and cut integration probe

`harness-local/tmp/dk0164-tile-integration-experiment.py` applies a test-only
in-memory tile patch, with an experimental reason code. It is not production
code. In its small art-ratio fixture, both fixed-span `place()` and automatic
`solve()` retain the healthy tile and cut the tall-art tile, with both overflow
settings. This does not exercise a section page-budget overflow.

Three integration hazards remain:

1. An all-cut middle tile section leaves the following section at C1 instead
   of B1. Recovery must handle empty-section accounting and preserve legitimate
   quiet notes, just as for story openings.
2. A narrower candidate can retain a tile that the wide candidate cuts, but
   the narrower tile fails the final minimum-measure page contract. A control
   with ordinary art and the unmodified fixed-span solver fails the same narrow
   contract. This pre-existing candidate/contract mismatch becomes reachable
   after recovery. A guarded schema-3 Postgres service test reproduces this
   failure and verifies no edition or seen rows are written
   (`backend/tests/test_dk0164_candidate_service_probe.py`). The one-item
   guard cuts only when a new page is unchanged; it is not the proposed subset
   algorithm. Do not commit a recovery candidate merely because it has fewer
   cuts; investigate an appropriate candidate-level validity check. A
   whole-paper contract check on an unfinished candidate is not assumed safe.
   A test-only filter using the contract's exact tile-measure calculation lets
   the service choose the valid wide candidate: it prints the lead, cuts the
   tall tile and saves the expected seen row for the lead. This tests only one
   contract rule. The same filter rejects every candidate for a reader-pinned
   narrow tile grid. A separate test-only adaptive column-count experiment
   changes that narrow grid from two tiles across to one, and the real service
   then saves the video and its seen row; unmodified code fails the contract.
   The owner chose to investigate the adaptive one-tile-across option: preserve
   the chosen block width and tile look when two readable tiles cannot fit.
   This is not implementation approval; the option has not been checked in a
   browser or proved against other layouts and conditions. A design must not
   silently discard a section if no candidate is valid.
3. A synthetic solver input offers the same item version in a failed tile block
   and a successful line block. The returned plan both places and drops that
   version. The service currently removes claims and writes Left out rows from
   non-partial cuts, so treating an attempt cut as a final item cut risks false
   explanations and seen state. A separate **unmodified service** fixture proves
   a related case is reachable: an oversized teaser row is cut in an earlier
   section, and the same video prints as a full line in a later section. The
   saved cut is attributed to the later section despite naming the earlier block
   and section in its params, and the printed item is not marked seen
   (`backend/tests/test_dk0164_attempt_service_probe.py`). The original synthetic
   same-section repeated-block input has not been shown service-reachable.
   Reconcile attempts against all actual placements and the teaser/reference
   rules before producing final cuts and claims.

A separate baseline characterization shows that automatic `solve()` silently
skips a one-block `brief` section, with neither placement nor cut, even though
fixed-span `place()` prints it (`backend/tests/test_dk0164_entry_probe.py`). Its
only generated `stack` candidate violates the role span check. This predates the
recovery experiment and must not be mistaken for an attempt-scope result.

Another unmodified Postgres service characterization finds that a normal media
block authored with `height: "quarter"` is parsed with that height, but reaches
the section walker with `height=None`
(`backend/tests/test_dk0164_height_service_probe.py`). The ordinary-block
construction omits the field; the Contents-block path passes it. This is a
pre-existing service issue. The owner selected fixing the omitted height for
all ordinary content blocks, not only media, as part of this revamp, subject
to seam review. Correction: proposed ADR-0044 applies height only to `line`,
`row`, `agenda` and `tile`; `story`, `lead` and `brief` deliberately ignore it.
After this distinction was explained, the owner requested investigation of
height semantics for all looks. That is not approval to truncate started
stories or override accepted ADR-0019. The restoration itself may change how
much content prints, so it needs consuming-surface tests for defaults,
non-defaults, overflow, and each applicable look. The page-budget experiments
must not be presented as proof that the current service already honors this
budget.

A test-only service patch that forwards the field exposes a second, independent
height issue (`backend/tests/test_dk0164_height_service_probe.py`). With ten
videos and a quarter-page, ten-row target, the current tile walker prints six
videos in two seven-row tile rows, cuts four for height, and marks the six seen.
The second row exceeds the target even though the first row already fit. The
stored rows start nine rows apart, so the occupied span is 16 rows. This occurs
with both `overflow: cut` and `overflow: continue`. With no authored height, or
with unmodified service forwarding, all ten print. The tile walk currently
forces at least one row on each loop, not only the first. Forwarding height
without correcting and testing that behavior would expose a mismatch with
ADR-0044's whole-entry budget. Whether the reader sees the charged gap needs a
separate rendering check.

A further guarded fixed-span solver comparison used a dynamic section and 30
short video tiles, each eight rows high. Without a height, all 30 print across
A1–A3. With `height: page`, four rows (12 tiles) print on A1 and 18 items are
cut for height, although the walk charged 32 of 40 budget rows and another
whole tile row fits that remaining budget. In `_place_tile`, page room and
remaining height are combined into `fits`; after any tile row has printed,
`fits < 1` takes the height-cut branch even when page room, not height, is the
limiting factor. This is a synthetic solver input, not a service-reachability
proof. Proposed ADR-0044 says both that whole entries may use the budget and
that the budget never adds a page; it is not yet clear whether a naturally
needed continuation page should be allowed in this case. Obtain the owner's
interpretation and review the seam before prescribing a fix or a cut reason.

The owner chose further investigation before deciding. A Postgres service probe
with test-only height forwarding then exercised 30 videos in a dynamic section
(`backend/tests/test_dk0164_height_boundary_probe.py`). Without a height, all
30 printed across three pages. With `height: page`, the current walker printed
12 on A1 and height-cut 18, with four seven-row tile rows charged against a
40-row target. An additional, test-only walker change separating page room from
remaining height printed 15 across A1–A2 and height-cut 15. Both overflow modes
showed the same result. The second page contains only one tile row in this
fixture. This experiment changes tile logic only; it does not establish a safe
fix for other looks, section budgets, page ceilings, repeated furniture,
continuation, or the known tile hang. After seeing this comparison, the owner
selected continuation within budget for further work and asked whether other
eligible content could fill spare space or the paper could be divided more
intelligently. Investigate that separately against section-opening and reading
order; do not assume arbitrary page sharing is allowed. This is not approval of
a production algorithm or a reserved-seam change. The owner expanded this task
to investigate varied newspaper layouts, visual hierarchy and section identity,
and is open to cross-section sharing where it fits and retains impact. The
specific rule and replacement of accepted ADR-0051 are not approved. A guarded
fixed-span example (`backend/tests/test_dk0164_band_probe.py`) failed the page
measure contract for a narrow two-across tile grid. With test-only one-across
and height-continuation changes, two tiles printed on A1, one on A2, and all
five neighboring stories printed on A2: the A1 neighboring band stayed empty.
This conditional solver case is not service-reachability proof or a band-first
solution; investigate cursor ownership, reading order and actual valid layouts.
A further guarded fixed-span experiment manually split three videos into two
separate blocks around five stories, with a test-only single-tile-across patch.
The real solver's page contract accepted two videos and four stories on A1,
then one story and one video on A2, under both overflow settings. This corrects
the earlier illustration that assumed all five stories fit A1. It demonstrates
geometry only: separate blocks and removing the remaining tiles do not preserve
the single grid's height budget, shared aspect, selection, identity, cuts or
claim lifecycle. It is not a service-reachable band-first algorithm. The initial
fixed-span overflow comparison mistakenly passed strings where `place` expects
booleans; both strings were truthy. The corrected test uses `False` and `True`
and reproduces the stated geometry in both modes. Service fixtures correctly
use authored `cut`/`continue` strings and were unaffected.

A subsequent test-only scheduler (`backend/tests/test_dk0164_band_resume_probe.py`)
parks the original tile block, including its item index and spent budget, until
the neighbor walks, then resumes the same block with geometry derived from all
original items. In one fixed-span dynamic section, both boolean overflow modes
place two videos and four stories on A1, one story and one video on A2, and cut
27 other videos for height. The three videos retain the same block key and
shared aspect; 33 of 40 height rows were used. This is still not production
code: the test keeps scheduler state outside `Walk`, drains after story tails,
and covers only one grid. An additional automatic `solve` of the same synthetic
section completed and returned the same placements and cuts on repeat, with 12
videos placed and 18 cut for height, under both boolean overflow choices. This
is a single fixture, not proof of candidate isolation: the test's mutable state
remains outside `Walk`. Multiple grids, exceptions, span changes, story tails,
ceilings, real-service state and termination remain unproved.

#### Investigating story and brief height

The owner selected prospective whole-item fit for further investigation on
stories, leads and briefs: the first printable item may exceed the target;
later items start only if their complete placement fits. This is not an
implementation approval. Two candidate meanings preserve the accepted rule
that a started story finishes:

- **Soft start threshold:** start the next story while the preceding stories
  have used fewer than the target rows; the next story can take the block past
  the target. A test-only patch printed two short stories taking 15 rows against
  a 10-row quarter-page target. A long multi-paragraph first story still printed
  across three pages; followers were cut, and the opener was not partial.
- **Prospective whole-story admission:** after the first story, start another
  only if its complete measured placement would fit the remaining target. A
  tiny growing-prefix oracle using real fixed-span layout admitted only one of
  those short stories; two required 15 rows. The first printable story remains
  exempt, so a long opener can still exceed the target.

`harness-local/tmp/dk0164-story-height-experiment.py` is a diagnostic only.
The soft patch uses a simplistic sum of placement rows, and the prospective
oracle reruns a one-block fixed layout. Neither handles competing bands,
deferred tails, actual page ceilings, prior block placements, block-header rows,
service cuts/seen state, or all looks. A too-large indivisible opener can still
fail for geometry; protection from a height budget is not a placement
guarantee. Height on a full story cannot be a strict hard page boundary while
the product also promises to finish started stories.

A further fixed-span, unpatched one-page budget experiment presents a real
policy tradeoff: a grid of four tall-aspect items followed by three wide-aspect
items prints three after the existing last-item-first budget shedding. An
alternative containing the first tall item and all three wide items prints four
within the same one-page budget because its shared aspect is shorter. A tiny
exhaustive oracle subsequently found a five-item subset, preserving the first
item; it took 17 fixed-span trials for this specific seven-item fixture. This is
a reference case, not a viable production search bound. See
`harness-local/tmp/dk0164-tile-budget-experiment.py`. The prior approval to keep
more tiles in a non-progress recovery does not by itself authorize changing
normal page-budget shedding. After reviewing rank-first, count-first, and a
protected-priorities-then-count approach, the owner approved investigating the
third for budget-constrained tile grids as part of the revamp. Honor the
printable section opener and other hard commitments, maximize retained tiles
within those constraints, and use rank for ties. This is an investigation
mandate, not approval of an implementation or a claim of global optimality.
Deferred overflow and competition among blocks still need an explicit objective.
For the seven-tile example with `overflow: continue`, unmodified fixed-span
placement prints all seven in rank order: three on A1 and four on B1, with no
cuts. Moving the five-item optimum to the first page would put some later-ranked
items ahead of earlier-ranked deferred ones; that does not increase the total
printed in this example. The owner chose to investigate protecting the
eligible section opener, then filling the section's tile grid by count. Retained
and deferred groups each preserve their original relative rank order and the
continuation keeps section identity. This may put a later-ranked retained tile
before an earlier-ranked deferred tile. This policy applies to tile grids, not
chronological lists; it does not yet resolve section-wide block competition.

A guarded test-only integration experiment found that optimizing the first
fragment alone is unsafe. In the seven-tile example, the five-item first-page
optimum leaves two tall tiles for the continuation; their shared aspect no
longer fits its opening page and the real solver repeats that page. The current
rank-suffix arrangement prints all seven. A tiny exhaustive partition search
of this fixture, requiring the opener, one opening page, all seven placements,
and no cuts, found a maximum of three tiles in the opening fragment after 43
trials; 26 trials were stopped by the no-progress guard. See
`harness-local/tmp/dk0164-overflow-experiment.py`. The search is a test oracle,
not a practical whole-paper algorithm. The first-page objective must account
for continuation feasibility and should not lose content that a compared valid
arrangement prints. Interactions with other sections and global optimization
remain open. As a positive control, changing the tall aspect from 1:4 to 1:3
lets the experimental five-first partition print all seven with no cuts: five
on A1 and two on B1, compared with the baseline's three and four. See
`harness-local/tmp/dk0164-overflow-feasible-experiment.py`. Both controls use
one fixed-width grid and test-only code; neither proves service behavior. Both
controls are also guarded characterization cases in
`backend/tests/test_dk0164_tile_probe.py`.

One bounded direction to investigate is to compare the existing rank-suffix
partition with the proposed count-first partition for a single grid. Evaluate
their continuations, prefer the alternative that retains more eligible items,
and only then favor a fuller opening fragment and the rank tie-break. In these
two examples this chooses three first when five would strand content, and five
first when both alternatives print all seven. This compares only two concrete
alternatives; it is not a proof that either is globally best. It also needs a
terminating continuation walker, truthful attempt-level reasons, a policy for
invalid or ceiling-limited candidates, and integration with other blocks,
furniture, Contents and claiming. Multiple grid choices cannot be combined by
an unchecked Cartesian product; a whole-paper cost bound remains open.

A one-page row-model prototype enumerates plausible shared aspects, caption
thresholds and aspect-vote constraints, then uses a count-indexed dynamic
program to prefer the earliest set of each size while retaining the protected
first item. It matched exhaustive subset selection in 960 deterministic
synthetic row-model cases of up to eight items. A separate exhaustive search
using actual fixed-span `place()` matched its choice in 50 cases of up to six
items; 104 non-progressing trial layouts were safely interrupted. See
`harness-local/tmp/dk0164-budget-selector-experiment.py` and
`harness-local/tmp/dk0164-budget-real-oracle.py`. A local 200-item synthetic
case with distinct aspects took roughly one second, but this is neither a
worst-case bound nor a whole-paper benchmark. The prototype models just one
front-only, fixed-width grid and one page; it does not handle other blocks,
continuations, overflow, persisted cuts, the hard ceiling or furniture.
Its correctness and practical cost outside the sampled cases remain unproved.

These experiments do not settle the semantics of page-budget shedding, deferred
overflow, ceiling failures, furniture, or Contents reconciliation. No production
implementation is approved by these results.

### Opening recovery alternatives (investigation, not a decision)

The owner asked to compare safe recovery and paragraph splitting before choosing
an approach. The page contract starts non-empty sections on fresh pages with a
section band, and does not permit a page that opens nothing unless it is an
already-started story's jump. It measures stories as whole structured blocks:
the opening block also carries story furniture. Section opening room can
therefore be smaller than the maximum room on a continuation page.

- **Bounded recovery with existing blocks:** Detect an unproductive opening,
  stop trying that same state, and record a truthful placement failure. This
  preserves whole-block rendering and is a smaller safety change, but does not
  print that story at that opportunity. `cut_unplaceable` currently means a
  block exceeds an entire page (ADR-0016), which the 38-of-39-row case does
  not; do not silently reuse it with a false meaning. A placement-space reason
  and its contract, later-section retry, and effect on the winner still need
  review. Preserve the separate hard ceiling failure.
- **Split paragraphs across pages:** Potentially print more long stories, but
  this is explicitly not built by `docs/page-contract.md` §11 and requires a
  contract extension, a violation code, measured fragment boundaries, frozen
  placements, and reader support. Existing stored block ranges and the reader's
  `partBlocks` operate on whole structured body blocks. Exact typography,
  furniture, jump lines, Unicode, and old-edition compatibility need tests.
  Non-text or otherwise indivisible blocks may still fail, so this does not
  remove the need for a progress-safe fallback.

An empty throwaway page is not an established third solution: it conflicts
with the page contract's entry-point rule and may waste space. A PyO3 rewrite
is not a solution to an unchanged-state loop. Reconsider native acceleration
only after termination is correct and profiling identifies a meaningful
compute-bound hotspot.

The owner chose to design a progress-safe fallback first and assess paragraph
splitting separately afterward. The owner confirmed that a truthful opening-space
failure with continued eligible content is preferable to failing the whole
edition. This is direction, not approval of a specific reason code or production
implementation. Current service selection happens before layout, so this safety
fallback alone does not provide a later section another opportunity; that remains
part of the placement-aware claiming work. A candidate is to detect an unchanged
`Paper` returned by the attempted page advance in the same story attempt, cut
that opening with a structured *section-opening space* reason, and continue
with the next eligible unit. `None` from `new_page()` must retain the existing
ceiling path. The probe confirms that returning `None` for the repeated state
wrongly produces `edition_page_limit` on the conditional input. The exact reason
code/params and its API contract need review; a section-opening space cut is
not proof that no generic page can hold the block.

Before implementing, check more than termination: a following short story must
still print where legal; a section with no printed stories must not create a
phantom page, section letter, Contents target, or seen update; and already
started stories must retain their existing whole-story continuation and
retraction semantics. A scratch, in-memory patch that only cuts the repeated
opening produced A1 for the front and C1 for the next printed section after a
middle section was entirely cut; with a short middle story it produced A1, B1,
C1. This is direct evidence that the simple guard alone does not settle empty
section accounting. `_walk_section` begins a selected section before it knows
whether any unit will print. It can also commit a pending quiet-section notice
at that point, so blindly restoring its old `Paper` would lose legitimate
printed content. A second scratch variant restores the earlier paper only if
no placements or notes were added: on these same two tiny inputs it gives A1,
B1 for the all-cut case and A1, B1, C1 for cut-then-short. A valid quiet-section fixture revealed two pre-existing differences that must
not be mistaken for patch regressions: unmodified `solve()` skips that quiet
section while unmodified fixed-span `place()` records a notice; and an unmodified
`place()` input with a note-only page raises a `page_count` contract error. The
same note-only error occurs with the experimental patch, so this case does not
validate the patch's quiet-note behavior. `backend/tests/test_dk0164_quiet_probe.py`
characterizes both observations. Both patch variants are test-only in-memory
changes, not production code; the current second variant is recorded at
`harness-local/tmp/dk0164-opening-experiment.py`. It disables the contract check
only to inspect the rejected quiet-note intermediate; that intermediate is not
a valid result. Neither variant proves the correct fix. Test quiet notes, each
furniture candidate, and the winning candidate's page-ceiling failure. The no-progress observation is an exact repeated state in this example,
not a proof that every possible solver loop has been covered.

### Contents pointer shape: owner-confirmed direction (investigation)

The Contents/placement feedback exists because a pointer's height depends on its
measured title, and that height changes the walk that decides which stories
print. The owner accepted a reader-visible tradeoff to remove that coupling:

1. **A pointer is a fixed-height page-contract unit.** Its height takes one of a
   small closed set of tiers (a normal row and one taller variant), chosen from
   the item's own title before layout, not measured from rendered text.
2. **The taller variant draws from the block's own spare capacity, not from the
   page.** A Contents block's total height stays fixed at `max` × unit height, so
   *which* entries exist cannot change the geometry of the block. A long title
   spends an unused row below it; when no spare row exists, that title is fitted
   or truncated to the normal row.
3. **Never a false pointer.** A pointer names a page the paper really prints on.
   An omission is permitted; a wrong page is not.

Why the third clause matters: the owner's first preference was simply a taller
variant for long titles. A tier chosen per entry still lets the *set* of entries
change geometry, so it does not by itself remove the loop. The invariant above —
block height fixed at `max` × unit — does, while keeping the taller variant the
owner asked for. This is a page-contract and look change: it needs an accepted
ADR and human review before implementation.

**Degradation ladder (owner-confirmed order).** A verified-but-ruder paper is
acceptable; incomplete Contents is acceptable but rare.

1. Verify exact Contents and print.
2. Otherwise verify a paper that refuses some recoveries. Contents stays exact.
3. Otherwise verify a paper that omits a pointer. Record an internal structured
   reason; no reader banner in the first form.
4. Never print a false pointer, and never fail a whole edition because a pointer
   is missing. Measure the omission rate before adding reader-facing treatment.

This ladder narrows the reconciliation problem: rung 2 usually prevents rung 3,
because refusing a recovery keeps Contents exact. It is direction, not approval
of the state machine below, and the exact tier threshold, fitting rule and unit
size remain to be designed and reviewed.

### Progress and atomic failure (owner-confirmed direction, partly implemented)

Every `solve()` must terminate, and the walk makes progress on every turn:

- **No repeated page.** Opening another page that returns the same state cannot
  help the unit that asked for it, so the walk records
  `cut_moved_for_space` with `params.reason = "opening"` and continues. A unit
  larger than a whole page is `cut_unplaceable` instead: size is the cause there.
- **No page that opens nothing.** A section that ends up printing nothing gives
  the sheet back, so the next section takes the letter. The cuts stand, so the
  edition still says why. Notes a quiet section already charged keep their rows.
- **The ceiling stays its own failure.** `EDITION_PAGES_MAX` is an atomic compose
  failure, not a recoverable cut, and it is never the answer to a stalled page.

**Tile recovery, first form (implemented).** A grid that cannot fit one row is
not cut whole. The walk removes the fewest tiles needed for a row to fit any
page, re-measuring the shared aspect and caption after every removal, and
tie-breaking to the earlier rank, so the opener survives (owner decision: the
largest printable set, then rank). `composition/look_measure.grid_geometry` owns
that measurement; the walk owns the policy.

**`cut_unplaceable` is look-scoped, not absolute (implemented).** The reason
records `params.look`, because "no page could hold that block" is a fact about
the block and its look. The hand-back therefore offers such an item to a block
whose `media` is the item's own type: a tile panel prints no body text, so it
holds a video whose indivisible paragraph no story block could. A same-kind
retry is refused, because that block would fail the same way.

Still investigation: a page-budget-aware grid choice (protected section opener
before maximising count) and the one-readable-tile-across narrow variant.

### State-machine sketch to review

For one frozen pool and layout, treat a pass as a deterministic transition from
(1) the ordered Contents inputs and (2) decisions carried from earlier passes to
a complete tentative paper and its next inputs. A state key must include every
carried value that can change the next transition: at least the ordered Contents
inputs, furniture alternative, and any persisted failed-pair or deferred-claim
decisions. Pointer IDs alone are insufficient if other decisions survive.

1. Load the user-scoped inputs once and keep seen history unchanged.
2. Build a tentative paper using its Contents inputs. Within each furniture
   alternative, give sections their first opportunity in order; keep deferred
   overflow claims provisional until their fragment has been processed.
3. Derive the next Contents inputs using the existing selection and pointer
   removal contract. Verify claim ownership, full placements, reasons and
   absence of duplicate full stories. Preserve the solver's existing choice of
   furniture candidate before applying the hard page-ceiling failure; do not
   turn a winning paper's ceiling loss into a recoverable placement cut.
4. Accept only a complete, internally consistent result. If inputs or other
   carried decisions change, continue. If the same complete state recurs without
   a verified paper, fail atomically under the owner-approved policy.
5. Write only the final accepted edition, cuts and seen rows; preview writes
   none.

This sketch does not establish how selection alternates with the synchronous
layout solver or how to update carried decisions without falsely excluding an
earlier eligible story. It does not establish a useful upper bound: a finite
candidate pool implies finitely many possible input combinations, but that count
may be impractically large. For illustration only, five ordered slots each
choosing among 200 candidates or empty have 201^5 possible raw combinations;
actual valid states may be far fewer. This is an upper-bound illustration, not a
claim that the algorithm visits them or that such work is necessary. The
200-item edition selection ceiling is not a bound on the loaded pool. Measure
real transitions rather than assuming either best or worst case. Deterministic
rankers, order and complete state equality must be proved and tested. A numeric
retry ceiling or silent fallback would be a separate decision.

Before implementation, specify and review the state transitions, termination
bound, cost, seam contracts, and handling of forward references, deferred
overflow, alternate furniture passes, reason records, preview, and failure
atomicity. Section selection calls an asynchronous ranker after filtering by
prior claims; the synchronous solver consumes already selected sections. A
hybrid must alternate these operations without assuming that a cached ranking is
valid for a different candidate set or importing service code into composition.
Any changed layer contract or reserved spec seam needs an accepted ADR and human
review before production code.

### Multiple grids and a story continuation: prototype counterexample

A guarded, test-only band scheduler with two grids and a multi-paragraph story
fails the page contract in an automatic solve: resumed grid tiles overlap the
story's A5 continuation, under either overflow value. The experiment drains
story tails before its parked grids. It then calls `new_block()` on the current
band without necessarily moving past that tail; `new_block()` resets the band
row. Thus a separate continuation queue is not enough: the design must account
for occupied bands, candidate-local state, tail ownership, and ADR-0019 before
sharing or resuming. This is a defect in the experiment, not a demonstrated
production regression or proof that all band-first designs fail. Its fixed
4/4/4 comparison renders the story as a brief and does not exercise a tail.
See `backend/tests/test_dk0164_multi_grid_probe.py`.

A test-only control that advances the band avoids this overlap in this example,
but resumes the first grid on A6, after the story tail ends on A5. It does not
prove the reading order is desirable. A separate injected exception leaves a
second parked grid in the shared external queue; retrying then fails the page
contract. Clearing that queue in `finally` makes this particular retry match a
clean run. It is not a proof of candidate-local ownership, reentrancy, safe
concurrency, page-ceiling behavior, or correctness on the service path.

### Section-owned queues and continuation ordering

A separate test-only prototype constructs a fresh namespace and parked queue for
each section-walk invocation. An injected resume failure leaves its abandoned
queue intact, but a later fixed-span attempt matches a clean attempt. A nested
walk also leaves its outer queue unchanged in that sample. The production
`Walk` has slots and explicitly copies state on `fork()`: promoting this idea
requires a defined ownership and fork contract, not a module-global queue or a
mechanical port of the prototype. Concurrency, ceilings, service persistence, and
other candidate interactions remain unproved.

For the same synthetic automatic candidate with two grids and a long story, the
test compares two orders. Tail-first puts the story on A3–A5 and resumes the
first grid on A6. Grid-first resumes that grid on A4, between the story opening
on A3 and its continuations on A5–A6. Both satisfy the current geometric page
check and use six pages in this case. The latter changes the walker's immediate
story-tail scheduling, so it is an alternative for review, not an approved
policy or evidence of general superiority. See
`backend/tests/test_dk0164_owned_queue_probe.py`.

### Ownership and progress obligations (investigation, not a decision)

A possible narrow boundary is one queue per `_walk_section` invocation, fully
resolved before that invocation returns. `_fit_section` may discard one fork
and retry with fewer items; abandoned placements, cuts, cursor, and parked work
must never enter the next fork. Overflow fragments need their own invocation as
well. If a future scheduler allows pending work to outlive the section walk,
this boundary is insufficient: the pending state must be part of the forked
candidate, with explicit copy, commit, and rollback semantics. The production
`Walk` cannot acquire state implicitly: it has slots and a handwritten `fork`.

With one finite squeeze list, `_fit_section` makes at most one more section walk
than the number of removable items, **provided each walk terminates**: each
unsuccessful budget iteration removes at least one item from that list. This is
not a whole-solver complexity bound; it excludes the cost of each walk, other
candidates, overflow, and selection/claim reconciliation. In the test sample,
28 walks settle a 61-item section, plus one overflow-fragment walk when enabled.
Each experimental invocation uses a distinct queue, and repeated results match.

The inner walker still lacks a termination proof. In particular, an uncommitted
page can be reopened without advancing the page count, so counting calls to
`new_page()` is not a progress measure. A complete design must show that each
step advances a finite item/body cursor, consumes a finite retry option, commits
new usable page capacity, or terminates with an approved structured outcome. It
must handle an item that cannot fit a fresh page without losing its neighbors;
the owner has not approved a general fallback policy. Height cut, section budget
cut, ceiling error, and no-fit are distinct outcomes and must not be conflated.

As a narrow ceiling control, the test temporarily lowers the paper ceiling to
one page and observes `EditionPageLimitError` at both public `place` and `solve`,
under both overflow settings, with a grid ceiling cut present in the attempted
walk. This is not a real 24-page test or evidence of transactional rollback.
See `backend/tests/test_dk0164_owned_queue_probe.py`.

### Fresh-page no-fit: detection versus policy (investigation)

The current tile walker measures one shared row height: it selects a block-wide
picture aspect and takes the maximum caption height across the entire block.
The row then has to fit the available room plus its footer. A single long
caption can therefore stall the whole grid even though a neighboring tile fits
alone. No-fit belongs initially to the current **grid configuration**, not
necessarily to every item or even to one independently measured item.

Two guarded controls in `test_dk0164_no_fit_probe.py` delimit the detector:

- A tile that cannot fit after a story on A1 prints on A2. Rejecting it from the
  current page alone would be wrong.
- With a very long caption and a healthy neighbor, opening a page eventually
  returns the same `Paper` while the tile index and measured row remain
  unchanged. In the current deterministic tile loop this is a fixed point: the
  same no-fit branch repeats. The healthy neighbor prints in a separate control,
  regardless of which item appears first in the stalled grid.

An unchanged paper is evidence of this specific loop only when the other
relevant state also cannot change. It is not a universal test for all page
transitions or for a future scheduler. A robust detector must compare the
applicable fresh-page capacity with the **same** grid's actual measured
requirements, including furniture, span, typography, aspect, caption and
footer; distinguish a real page ceiling and a spent height allowance; and
account for first-page furniture and continuation state. It must not assume
that a current-page shortage means fresh-page no-fit. A fresh-page retry must
also have a finite bound. These controls do not prove such a detector correct
across all geometry, candidates, or real services.

The owner now favors adapting the paper or presentation to retain items before
omitting content, to support dynamic curation across varied source types. This
updates the earlier skip-first preference. Removing a demonstrably responsible
item with a structured reason remains a possible fallback. Exact allowed
adjustments, detection, culprit selection, reason contract, and behavior for
ambiguous failures remain unapproved. Another possible policy is to reject the
composition with an explicit error. Rejecting is
simple but loses the edition. Removing an item preserves others but changes
claims and can change the block-wide aspect and height, requiring bounded
re-evaluation. Adjusting presentation retains items but changes the paper's
appearance and needs constraints. It is not yet established how to identify a
culprit fairly or how these policies interact with all candidates and the
existing `CUT_UNPLACEABLE` contract. Detection itself does not choose a policy.

### Selection rank and the finished paper

The owner confirmed that selected items need not print in strict rank order.
A coherent layout may group standalone videos into a Watch panel even when
articles and videos were interleaved by rank. Rank can matter more when scarce
capacity forces a selection or omission; meaningful prominence still matters.
This is a direction for the design, not an approved algorithm or a relaxation
of section precedence, cap reservations, or ownership rules. The interactions
with block assignment, Contents, overflow, structured reasons, and bounded
candidate selection need explicit design and review.

### Editorial evidence is not a scoring formula

The owner preferred the grouped Watch version of the six-item local section
study and found it cohesive. This is one positive response to a synthetic mockup,
not evidence that grouping always improves an edition. In that mockup at 1440px,
the grouped sheet was taller and had a larger difference between the last-item
bottoms of its two columns than the rank-ordered sheet (739px versus 655px;
226px versus 111px respectively). These are CSS geometry observations, not
print measurements, reader outcomes or quality scores. Whitespace may itself
be useful. Evaluate grouping with different selections and actual content,
including cases where grouping may obscure topical relationships, before
selecting a composition objective.

A second schematic study (`harness-local/tmp/placement-claiming-lab.html`:
`#competing-groupings-study`) contrasts grouping by media format with grouping
by topic using the same five invented items. Each of two topics has an article
and a video. It illustrates competing reader goals—finding videos versus
following one topic. The owner preferred the topic grouping in this example
because it feels cohesive; this is one qualitative judgment, not a general
rule. Topic links are supplied by hand; no evidence yet shows the composer can
infer them reliably or without
inappropriate cross-source associations. In this one desktop mockup the topic
version is shorter, but mockup height is neither print cost nor a quality score.

### Selector shape and the dry-run gate

`backend/tests/test_dk0164_tag_routing_spec.py` holds the agreed semantics and
now passes. The selector shape is additive: a flat `feed.tags` list keeps OR, and
a new `feed.groups` list holds groups whose terms must all match. Rules: an
origin or channel word matches the source; a kind word matches the item's own
kind, and only when the source offers that kind; narrowing removes a kind from a
source's labels and never adds one.

Implemented so far, in the matcher only: `Feed.groups`, `_feed_of` reading
`groups` from either stored shape, and `_selects` resolving terms per candidate.
The vocabulary is one fact in `composition/kinds.py`, derived from `DEFAULT_LOOKS`
and the facet adapters; `test_dk0164_kind_vocabulary.py` fails when an installed
plugin declares a kind outside it, or when a printable type is missing. That test
found real drift on its first run: `anime_episode` and `photo` were printable but
were not kind words, so selecting them would have matched whole sources.
`test_dk0164_tag_collision_probe.py` shows the hazard directly: a bare `video`
label selects only video items, where it used to select the whole source.

Still open: the source UI, the collision conversion, the scoped backfill, and the
plugin contract for kind seeding. `groups` is now accepted by the layout
validator and read by the matcher; the editor does not write it yet, so an AND
selector is reachable from a stored layout but not from the paper's own UI.

Before any backfill runs, produce a deterministic, per-user dry run that lists
each source whose tags would change, each section and block that selects it, and
the item count before and after. The report must read nothing outside that user.
A source with no affected section still appears when its tags change, so the
reader can see the label edit. No backfill runs without the report and a seam
review.

The per-source half exists: `services/source_tags.py` plans every edit without
reading or writing anything. A declared kind is added; a kind word the source
does not declare becomes a label such as `video-label`, keeping the reader's word
so an old section still finds the source; a label that is already taken gets a
numbered variant; any other custom tag is untouched. The plan is ordered by alias
and identical for any input order.

The whole report exists and is read-only: `GET /sources/tag-dry-run`
(`services/source_tag_report.py`) reads one user's live links, plans the edits,
and compares **each stored selector** — the section's and any block's that names
its own sources — against the composer's own matcher on that paper's own pool.
It reports the source aliases gained and lost and the item count before and
after, and lists only selectors whose item set would change. Nothing is written,
so a mistake cannot escape: applying the plan is a separate, reviewed change.

One consequence the report makes visible: once `video` is a kind word, a section
that spelled `video` to mean "that source" loses the source, because the tag is
converted. The report counts that loss before it happens. A reader who wants the
old selection keeps it by pointing the section at the converted label.

### Legacy collision rule (options, one recommendation)

`backend/tests/test_dk0164_tag_collision_probe.py` pins today's behavior: a
selector matches a source by its tags, so a source tagged `video` is selected
whole, including its articles. Once `#video` matches item kind, a reader's
existing custom `video` tag silently changes meaning.

Recommended (owner-confirmed 2026-11-07): reserve kind words from now on, and convert an existing colliding
tag into an explicit source label the reader may rename, with a one-time notice.
Because the label stays on the source, a section that used the old word keeps
selecting the same set. Alternatives are worse in different ways. Letting both
readings apply keeps today's output but makes the word ambiguous, and the page
cannot show which reading fired. Refusing only on new saves leaves old and new
sections that spell the same selector matching different sets. Whichever rule is
chosen needs a deterministic dry-run per user that reports affected sections and
item counts before it takes effect.

### Owner direction on default tags and item routing

The owner wants origin and type defaults such as `#substack` and `#video` and
wants them to apply to existing sources as well as new ones while keeping custom
tags. They clarified that `#video` selects **video items only**, including from a
mixed source, not every item from a source that also emits video. Combined
`#substack` and `#video` selectors keep OR semantics: all Substack items plus
standalone videos from any source. Embedded video within an article is not
thereby an independent item. Saved section results may change; the owner
approved that outcome in principle.

Three refinements follow. A reader **may narrow** a source to a subset of the
kinds its plugin declares; a request to widen is refused. AND is expressed as an
explicit **group** in which every term is required, while OR stays between
groups, so a flat list keeps today's behavior. Source tags are **editable
fields** rather than read-only chips. The editable choice is safe only if the
stored plugin identity and the plugin's declared kinds remain the facts that
validation reads: an edited tag is a routing label, so it can narrow what a
section selects, but it must not make the paper assert that a plugin emits a
kind it does not. Editing a kind outside the declared set is refused. A name
that collides with a reserved kind word needs an explicit rule.

Today Substack creation seeds `substack` and `article`; configured plugin
creation derives kinds from `produces`, and feed/block matching operates on
source aliases and source tags, not candidate kinds. `substack` is reserved by
the current channel API. There is no installed YouTube plugin. Item-level
`#video` therefore requires a deliberate change, not just a backfill. Resolve
meaning when aliases and tags combine, tag mixtures beyond the confirmed OR
example are selected, a user already has a custom tag named `video`, source classifications
change, an existing source was intentionally edited, or manifests are stale.
Specify per-user scoping, deterministic backfill, compatibility for saved
layouts, UI representation and structured explanation before implementation.
The owner-approved outcome does not approve a particular migration or stored
versus derived tag design.

### Relationship evidence inventory (investigation)

The topic-grouping study hard-codes relationships. Inspection found these
signals, with different meanings and limits:

- A candidate's canonical URL supports the existing duplicate/seen checks; an
  equal URL suggests the same resource, not two different resources covering
  the same topic. URL aliases and normalization need their own validation.
- Source aliases and user/source tags route sources to sections. The tags are
  source configuration, not proof that two individual items concern the same
  event. The assigned section or block is also an editorial context, not proof
  of a specific article-to-video relationship.
- The composition pool carries item identity, type, time and source, plus a
  title and payload (`PoolCandidate`); body blocks and title can reach the
  layout item. Text overlap or proximity in time may be useful for a
  suggestion, but can falsely join unrelated events or perspectives. The
  inspected composition path has no established topic-grouping mechanism.
- An explicit article hyperlink or video embed could be strong evidence that
  the publisher references a resource, **not** automatic proof that the sources
  agree, that a publisher endorses it, or that the two belong in one package.
  Crucially, the shared RSS/Atom parser currently flattens links and drops
  link targets; its body-block set has no video embed kind. The Substack plugin
  uses the shared parser, including after its separate full-text retrieval.
  `test_dk0164_relationship_probe.py` verifies one synthetic RSS `<a>` plus
  `<iframe>` loses both targets while retaining surrounding article text. It
  does not measure real feeds or all embedding forms.
- This repository currently has RSS, Substack, and events plugin directories;
  a video facet adapter exists, but that does not establish an installed
  YouTube ingestion plugin. The Watch examples are design examples, not proof
  of available source data.

Candidate directions, not approved behavior: preserve bounded, sanitized
publisher-supplied references with provenance; recognize exact matches to
already-ingested eligible items without fetching external targets; and make any
weaker text-based grouping conservative and separately evaluated. Respect the
plugin boundary, per-user scope, immutable item versions, private/paid content,
network policy, and structured reasons. Never log item text or raw link
payloads. Data model and SDK/body changes can touch reserved seams and require
accepted ADR and human review. Do not create independent items, change seen
state, or infer endorsement merely because a link is present. A safe fallback is
ordinary section organization without a claimed cross-item relationship.

### Presentation adaptation: first controlled example

The owner clarified that the paper should adapt to varied sources, but layout
quality remains part of curation. Retaining every item is not an absolute rule.
The test-only no-fit probe now forces a 16:9 grid aspect in the two-video
interaction case. In that one fixed-span sample, both items print in authored
order and no cuts are recorded; the unmodified tall-aspect configuration stalls.
This is an injected override, not a production fallback, a reason contract, a
page-contract proof, or a crop-quality evaluation.

The local `harness-local/tmp/placement-claiming-lab.html#editorial-fit-study`
shows the blocked tall crop, forced wider crop, and an omission comparison. The
art and surrounding page are invented; the caption is condensed and geometry
is not to scale. A wider crop removes part of a portrait. It may damage the
meaning or quality of real artwork, so fit alone cannot justify it. The exact
allowed adaptations, their ordering, editorial quality criteria, source-specific
crop constraints, and treatment of unsuccessful alternatives remain open.

### Culprit attribution counterexamples (investigation)

`test_dk0164_no_fit_probe.py` exercises the same fixed-span, fresh-page grid
through `place`, with a test guard to interrupt the known loop. These are small
counterexamples, not an algorithm or proof for all widths:

- One huge caption plus a healthy item: the healthy item fits alone; the huge
  caption does not. Removing the huge item leaves a fitting grid.
- Two huge captions plus a healthy item: no **single** removal makes the full
  remainder fit. Both oversized captions must be addressed for that remainder
  to fit; a one-removal improvement test alone finds no solution.
- A tall-art item and a long-caption item each fit alone. Together, in one
  order, the tie selects the tall aspect and the grid stalls. Removing either
  makes the remainder fit; reversing them selects the wider aspect and fits
  both. The observation does not establish a unique bad item, and reordering is
  a reader-visible choice.
- An extremely tall-art item stalls alone but fits with two wide-art neighbors:
  their shared aspect wins. Single-item no-fit alone is not sufficient reason
  to remove that item from a fitting grid.

The owner's preference to adapt presentation before skipping items does not
settle interaction-only cases, multiple sufficient removals, or ties. Do not silently
call an arbitrary participant bad. Candidate feasibility and structured reasons
must be computed in the actual candidate context, not attributed from an
isolated item check. Exhaustive subsets are exponential. Even trying every
single removal can repeat whole-grid measurement and later paper placement;
its cost at the required pool scale and across solver candidates has not been
established. A fixed retry limit cannot be used as proof that no solution
exists. Preserve authored priority and item/claim consistency when assessing any
bounded alternative; the exact policy for ambiguity needs owner alignment.

## Consequences

### Positive
- A later section can print a story that an earlier eligible section could not.
- Placement and explanation can agree without treating a printed story as left out.

### Negative
- Claiming, selection, and page solving interact across section boundaries.
- Reconciliation may require extra solver work and a reason-contract change.

### Neutral
- Existing editions remain immutable; future compositions may differ.

## Alternatives considered

- **Provisional claims without reconsideration:** current behavior; loses a
  recoverable placement.
- **Bounded whole-paper replay:** feasible direction to investigate, but a
  permanent failed-pair exclusion is conservative when pagination changes and
  repeated whole-paper solves can be expensive. The owner requested incremental
  investigation before choosing.
- **One-way incremental placement:** attractive locally, but forward Contents,
  deferred overflow and alternate furniture passes are not yet reconciled.
- **Hybrid incremental placement:** investigation approved; termination,
  complexity and correctness remain unproven.
- **Enumerate candidate assignments:** a finite exhaustive search could test
  alternatives, but even two choices for each of 200 items make 2^200 cases.
  No practical cost bound or general existence proof is established; this is
  not a viable proposed implementation.

## References

- `backend/tests/test_dk0164_hand_back_contract.py` — the three-case plan-level contract
- `backend/tests/test_dk0164_hand_back_service.py` — the recovery and no-recovery cases through `compose`
- `backend/tests/test_dk0164_contents_probe.py`
- `backend/app/services/compose.py`
- `backend/app/composition/plan.py`
- `docs/composition.md`, `docs/page-contract.md`, `docs/extension-seams.md`
