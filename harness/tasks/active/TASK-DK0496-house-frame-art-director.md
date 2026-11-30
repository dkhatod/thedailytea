---
id: TASK-DK0496
title: "House frame: art director loop, palette tokens, cover and contents as data"
owner: "Dhruv Khatod"
branch: ""
base: "03339786edcc965f32c6bb0a766903f257d0ab6e"        # brief's lane/merge-batch-3 base; gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Ship the cream house palette, a one-command art-director loop, and cover/contents families as style data. The paper must read as one clean house across cover, contents and sections, and the loop must show real days in under 30 seconds after a style save.

## Non-goals

No restyling of Release, More or Reading beyond palette-token effects. No new study, no product Look branch, no unowned file edits.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** mixed.html sets the house colours and type; covers.html supplies six structural families, repainted into that house. A cover row is data only when a schema-typed row can name it and covers.py keeps the procedure.
- **Questions asked:** pending at KICKOFF: ADR amendment number at this base, and whether the reader-visible Print.svelte white fallback is in scope. Recorded in evidence/house-frame/EXIT-KICKOFF.md.
- **Beyond the ask:** make a style-file change produce a timed, checked proof page so the next visual lane never judges a mockup in isolation.
- **Raw material:** base-commit token/look/cover JSON and covers.py; real nightly days 2026-11-28/29, real no-pictures and quiet days; mixed.html and covers.html at 100%.
- **Method and tools:** red tests first, typed rows in contracts, stdlib watcher, product compose path (compose_days.py), product contrast critic, 100% browser crops.
- **Independent proof:** failing typeless-row test turns green, two-seed byte guard, kiosk data-only probe, timed five-edit loop log, and native-size frame crops with the check table.
- **Rewritten ask:** repaint the house, move cover-row values into style data, and prove both with one timed real-day loop and a kiosk data-only flip.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the reader sees one clean house; a designer edits style JSON alone and sees checked real-day spreads.
- **Plausible failure:** a palette looks right in tokens but a Python literal or Look branch keeps the old green; a new cover row is data but the chooser cannot read it.
- **Falsifier:** add a poster row with zero Python edits in a probe commit; flip a Kiosk style file and list every value that refuses to move; run the contrast and accent checks on composed plans.

## Plan
1. KICKOFF: re-run facts, read mockups at 100%, design the loop, ask material questions.
2. LOOP: build the watcher + check table, demo five style edits under the heavy lock.
3. TOKENS: repaint tokens/looks and update consumers, commit as a standalone change.
4. EVIDENCE: move cover rows into data, add poster row, run focused tests and 100% frame review.

## Progress
- 2026-11-30: task created in worktree thedailytea-wt/house-frame at base 03339786; KICKOFF facts and two-nightly preflight run.
- 2026-11-30: KICKOFF approved. Manager added the shared primitive effects (r7 faults 1/2/7) to this lane: keep a crisp scrim, remove the smear and credit slab; tokens/effects land in the early TOKENS commit. Amendment 27, schema 13, weighted line now, bar later.
- 2026-11-30: LOOP built and exited. Five-edit timed log 15.5–16.1 s per valid save, 0.5 s typed bad key; 13 focused tests, ruff, pyrefly clean. One-page anime nightly shown at 100% and reported to the manager, not fixed.
- 2026-11-30: Ruling accepted LOOP; rebased on lane/integration@fec6d9e1. Loop commit 24852dc1 after two fixes (measured crop pad, typed style error survives a bad key). Five-edit demo at the rebased base: 34.9–36.8 s per valid save (target missed: day-29 grew to 10 pages at the new base), bad key typed in 0.3 s.
- 2026-11-30: TOKENS committed as 4df1a05b: cream house palette, text-safe deep gold, Watch dark-plane row named in style data, Primitive effects cleaned, Print fallback removed, generated CSS synced. Deliverable 3 (cover rows/POSTER/amendment 27) deferred by owner direction.

## Recall
### 2026-11-30T05:32:07+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-30T05:32:07+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-30T05:32:07+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-30T05:32:08+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
### 2026-11-30T05:32:08+00:00 rendering: INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Commit 24852dc1 — art director loop + day-only reel glob.
- Commit 4df1a05b — house palette and shared effects.
- Evidence: harness-local/agent-workflow/evidence/house-frame/{EXIT-KICKOFF,DESIGN,EXIT-LOOP,EXIT-TOKENS,EXIT-EVIDENCE,SELF-REVIEW,LOOP-DEMO}.md and native PNGs.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The loop writes a checked page after a style save | `harness-local/agent-workflow/evidence/house-frame/LOOP-DEMO.md` -> save→page rows | 5 edits, bad key typed in 0.3 s | At the rebased base valid saves are 34.9–36.8 s, over the 30 s target |
| The house prints cream paper, ink and one text-safe gold | `evidence-day-2026-11-28-cover-a4-100.png` -> pixel histogram | `#f2eee4` 799141 px, `#876223` 513 px, 0 black / 0 legacy-green | Cover-family drama is deferred; no photographic lead yet |
| Watching is a data-declared dark plane, not a forced cream page | `backend/tests/test_curated_looks.py::test_the_watch_plane_is_one_dark_look_named_by_style_data` | pass; accent ratio 7.91:1 on `#1b211c` | No composed page selects the Watch Look yet; release-page lane owns wiring |
| The colour flip is data-only | `harness-local/agent-workflow/evidence/house-frame/kiosk_probe.py` + `kiosk-*.png` | ground/ink/accent/rules/grid moved with 0 Python/Svelte edits | Grotesk face and duotone treatment have no data/assets here |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- Two-seed byte guard fails at the pinned base (clean-worktree proof in EXIT-EVIDENCE.md); not owned by this lane.
- `k__` credits and `News 0` remain reader-visible; owners named in EXIT-EVIDENCE.md.

## Terminal Status
- **Current state:** EVIDENCE exit delivered; two commits ready for manager merge.
- **Next action:** manager merges 24852dc1 then 4df1a05b; cover families/POSTER wait until after Edition 1.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
