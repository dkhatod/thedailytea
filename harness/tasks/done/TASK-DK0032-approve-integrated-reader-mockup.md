---
id: TASK-DK0032
title: "Approve integrated reader mockup"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-19"
updated: "2026-10-19"
---

## Goal

Build one browser-openable integrated mockup of the approved reader rebuild and request owner approval before any product implementation. Exercise newspaper shelf/focus, single row, magazine turn, navigation, continuation jump and full-article overlay.

## Non-goals

No product reader code, migrations, stored annotations, or actual API calls. The mockup is disposable sample content.

## Definition
- **Beyond the ask:** Preserve access via keyboard/reduced-motion and label demo-only controls so a polished prototype cannot be mistaken for shipped functionality.
- **Raw material:** `docs/reader-rebuild-design.md` (camera, modes, handoff), `docs/adr/0015-reader-rebuild.md`, and the two `docs/mockups/study-reader-*.html` prototypes and their source interactions.
- **Method and tools:** Create a dependency-free HTML/CSS/JS mockup; reuse gesture spike mechanics and warm-bar styling; verify script syntax, browser interactions and screenshots on desktop/mobile via Chrome DevTools.
- **Independent proof:** Automated browser assertions for opening page, shelf snap, tabs and mode location, continuation, magazine last sheet and overlay plus screenshots reviewed against the approved design.
- **Rewritten ask:** Deliver an integrated interactive mockup with these flows for owner review; make no product change until its appearance and movement are approved.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Build a single self-contained HTML mockup from the approved design and prior studies.
2. Browser-check interactions on desktop and narrow viewport, fixing demonstrable defects.
3. Hand off for owner feedback; do not begin product implementation.

## Progress
- 2026-10-19: Created integrated review mockup and browser check. Fixed hidden-stage fit on narrow screens and shelf click under pointer capture. No product code changed.
- 2026-10-19: Owner requested icon-only modes, sections inside existing navigation, an All pages grid item and separate zoom stops. Updated the mockup and design; browser test now checks trackpad release between fit and shelf.
- 2026-10-19: Owner clarified the bug is skipping two spreads, chose one desktop bar / phone tab row and contextual article tools. Reproduced a second wheel turn 650ms after the first; added one-turn latch and magnified edge guard, then redesigned the sample article reader with note panel.
- 2026-10-19: Owner reported lone-page→spread showing 107%, swipes working once, no lock at the edge, and asked for a saved article font. Reproduced 107% at 1100px and a swallowed swipe 350ms after a turn. Fixed fit-aware page changes, replaced the 850ms latch with a 300ms quiet gap, made edge turns land fitted, removed the section dropdown, made tabs compact, made the grid a centred toggle, replaced the sideways Single row with a vertical stack, enlarged the gear, and added a browser-local font demo. Magazine settle reduced from 444ms to 293ms (keyboard) and 232ms to 159ms (swipe).
- 2026-10-19: Owner asked for no Single-page vignette and a calmer home for the gallery control, plus smaller boxed page numbers. Removed the vignette; tabs are now 22px bordered boxes (~30px wide); the grid glyph became a narrow boxed **All** toggle at the head of the strip behind a hairline rule.
- 2026-10-19: Owner rejected `All`. Chose placement A after an options review: the gallery is now the outermost zoom rung (`[▦][−][Fit][+]`), the page strip holds page numbers only, and the bar is divided into `modes │ scale │ settings`. Numeric readout hides below 410px so a 320px bar does not overflow. Awaiting review.
- 2026-10-19: Owner asked for a generated newspaper texture, switchable paper colour (bright or newsprint) and ink that looks pressed into the sheet. Added a `feTurbulence` grain tile multiplied over pulp gradients and a press mark on the type, plus a `Bright`/`Newsprint` preset control in Settings persisted in `localStorage`. Awaiting review.
- 2026-10-19: Owner scoped paper to the edition only. The article overlay now has its own palette (`light`/`sepia`/`night`) chosen from an `Aa` popover that also holds serif/sans and text size; grain and press mark are gone from the reader. Awaiting review.

## Recall
### 2026-10-19T17:50:17+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/reader-rebuild-review.html` — integrated browser-openable mockup.
- `docs/mockups/reader-rebuild-review.test.cjs` — desktop, phone and reduced-motion browser checks.
- `docs/reader-rebuild-design.md` and `docs/adr/0015-reader-rebuild.md` — proposed design and decision; approval gate documented.

## Claims
- kind: command_ran
  command: node docs/mockups/reader-rebuild-review.test.cjs
  result: pass (desktop, narrow viewport, reduced motion)
- kind: command_ran
  command: git diff --check
  result: pass
- kind: criterion_met
  criterion: Integrated mockup is available for review before product implementation
  evidence: `docs/mockups/reader-rebuild-review.html`; browser check above

## Blockers
- Owner has not yet reviewed and approved mockup appearance and movement. No product implementation until approval.

## Terminal Status
- **Current state:** IN_PROGRESS — mockup prepared for owner review; not READY_FOR_REVIEW and no product work begun.
- 2026-10-19: Owner asked to disable spotlight/vignette, add Left/Right paging and scroll snapping to Single page, slow the Magazine turn slightly, fix the magnified edge turn dying until the gallery is reopened, and to discuss a realistic page-turn plus texture/text variants. Desk is now flat; Single pages and snaps; turn is 360 ms; edge arming persists behind a visible hint; page-turn and texture options are with the owner. Print recorded as a separate white-stock output.
- 2026-10-19: Owner chose page-turn approach A and kept the single `Print` texture treatment. The turn now builds and paints the uncovered page before the first frame and swaps the landing page only under the leaf (p>.88 / p<.12), with the cast shadow moving to the leaf's travel side; verified by slowing a scratch copy to 3 s. Measured: 32-slice leaves cost the same per frame as 12 (16.7 ms mean, no frame over 24 ms), but live-DOM build cost rises from 3.9 ms to 32.2 ms.
- 2026-10-19: Decided to ship the rigid leaf. Built and inspected a 20-slice, 118-degree arc variant at 3s and rejected it: horizontal compression plus visible slice seams, worse than the rigid sheet. Rasterising the leaf also rejected (foreignObject needs inlined CSS, drops the grain blend, not reusable by the Svelte product). Kept a `--sw` slice-size token so leaf width and slice count have one source of truth.
- 2026-10-19: Owner reported the leaf rendering the article mirrored and flashing at the end of the turn. Reproduced by sampling a 20s turn; isolated the cause to nested `preserve-3d` slices defeating backface culling. Collapsed the leaf to a single rigid plane with explicit per-frame face selection; frames now show upright text before 90 degrees and the destination page after, with no end-of-turn flash.
- 2026-10-19: Owner asked for a slightly slower turn that still feels convenient. Base 360ms to 450ms, floor 150ms, camera 0.46s, and a mid-turn press now queues one step instead of being dropped by the busy guard. Measured 457ms full turn; two rapid presses both land.
- 2026-10-19: Owner disliked mode-switch transitions. Replaced the stale-transform reframe with anchor continuity: the page being read is pinned to the same screen rect, then settles over 300ms while the old stage fades out. Also deleted `docs/reader-design.md`; reader design now has one owner, column mode withdrawn from ARCHITECTURE §3 and layout-and-rendering §5/§7/§8, and reader routes moved to auth-and-api §4.
- 2026-10-19: Owner reported newspaper swipe-to-next-spread failing after the first turn and asked for a snap in Single page. Replaced the accumulate-then-jump model with follow-and-settle (proportional pull, commit on release, spring back), ended the wheel run on release instead of a 300ms timestamp, fixed the magnified branch never ending its run (the actual stuck-swipe cause), and corrected the single-page snap anchor. Tests cover following, spring-back, one-spread-per-swipe, and free-vs-snapped single-page stops.
- 2026-10-19: Owner asked for (a) no lag when changing newspaper pages, (b) a magazine cover with the paper name, edition number and a page gallery you can click, and (c) a hard guarantee that one swipe moves at most one spread. All three are in the mockup: commits are immediate (68 ms, settle 340 ms), the cover is a real leaf before page 1 that the camera centres while closed, and gesture runs now end on a quiet gap that every event resets, so a violent flick plus its momentum advances exactly one spread. Owner still to review the cover on real hardware: whether a centred, closed cover is the right feel, and whether the cover should replace the All pages overlay for good.
- **Next action:** Ask owner to retry newspaper fit, rapid swipes, the guarded edge turn and Magazine turn speed on a physical trackpad/touchscreen, plus the article font choice, the regrouped bar, both paper tones and the three reader backgrounds, Single-page arrows and snapping, and the persistent edge hint. Seek explicit approval before product implementation, then run full verification before review gate.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
