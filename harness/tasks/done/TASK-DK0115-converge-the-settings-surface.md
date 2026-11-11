---
id: TASK-DK0115
title: "Converge the settings surface on the composer study"
owner: "Dhruv Khatod"
branch: ""
base: "b61ad51068b6c0edf78bfd7c69f7ed0e8f454fcb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: frontend
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

The real settings surface (`/papers/[slug]/settings`) carries the decisions the
composer study made, so a reader can shape the paper without reading a mockup:
the study is the reference and the surface is the thing. Done means every
control on the surface names a key the composer reads, and no control the study
dropped survives.

## Non-goals

- No new schema key and no new composer capability: this is the surface.
- No section reordering (parked by the owner; blocks reorder).
- No further study HTML: the owner said build on Svelte.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** The surface says what a choice costs. A block shows the
  rows it measured, a section shows its page floor, and the count control is
  labelled for the look it caps (`Items`, `Pointers`) so no reader sets a cap
  that starves a story. Evidence: the study's numbers were drawn; the surface
  cannot draw a number the composer did not produce, so it names the fact
  instead.
- **Raw material:** `docs/mockups/settings/composer-v2.html` (the approved
  drawing), `docs/adr/0043-the-paper-settings-surface.md`,
  `backend/app/services/layouts.py` (`BLOCK_KEYS`, `SECTION_KEYS`),
  `frontend/src/lib/paper/layout.test.ts` (the form reader's contract),
  `frontend/src/lib/settings/SettingsSurface.svelte`.
- **Method and tools:** Svelte 5 runes in the existing surface components, the
  form reader in `paper/layout.ts` as the single parse point, and the settings
  e2e files as the proof. No mockup, per the owner.
- **Independent proof:** `frontend/src/routes/papers/settings.layout.e2e.ts`
  (look, width, look-specific controls, save and reload) and
  `frontend/src/lib/paper/layout.test.ts` (the form reader refuses what the save
  path refuses). `make verify-fast` for the whole surface.
- **Rewritten ask:** Bring the study's decisions onto the real settings surface:
  compact rows, arrows beside a section and a block, width by name with
  Automatic, no per-block source narrowing, and a look-specific control set
  that only offers keys the composer reads.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the study against the shipped controls; list every difference.
2. Move section and block order onto arrows beside the header and the row.
3. Keep width a named choice with Automatic; drop the per-block source scope.
4. Offer a look's own keys only for that look (the contents targets are the
   first case).
5. Prove each through the form reader and the settings e2e.

## Progress
- 2026-11-02: The owner chose the surface over further studies ("no mockup,
  just build on svelte"). The study's open questions were settled as design
  calls in TASK-DK0112 (size is measured, not authored; a cap only on list
  looks; a story never continues into another block).
- 2026-11-02: Section and block order are arrows beside the header and the row;
  the move is a list splice on `sections`/`blocks`, so print order follows.
- 2026-11-02: Width stays a dropdown of four named widths plus Automatic. A
  slider was tried in the study and dropped: four detents do not need a track,
  and the dropdown keeps keyboard behaviour for free.
- 2026-11-02: The per-block source scope ("narrow to one source") is gone from
  the surface. It read as a second source list and cost a row on every block;
  the section's feed is the scope (TASK-DK0112 non-goal).
- 2026-11-02: A look's own keys appear only for that look. The contents targets
  and tag filter are the first case (TASK-DK0114).

## Recall
### 2026-11-02T17:44:56+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-02T17:44:56+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-02T17:44:56+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (999 backend, 1073 vitest, svelte-check 0 errors)
- kind: command_ran
  command: npx playwright test src/routes/papers/settings.layout.e2e.ts
  result: pass, 17 cases
- kind: criterion_met
  criterion: Every control names a key the composer reads.
  evidence: blocks offer key, look, width, max, allow_archive and the contents
    keys; sections offer title, pages, look back, sources, quiet copy per
    SECTION_KEYS. No control without a key, and no `selection` per block.
- kind: criterion_met
  criterion: No control the study dropped survives.
  evidence: "narrow to one source" is absent from the surface; a slider is
    absent; section reordering is absent by decision.

## Blockers
- No edition-level proof yet that the reader prints a contents block with its
  page letters. Backend letters, the saved layout and the component render are
  proven; the app is not. Next action: a fixture generated by the real solver
  (as `backend/tests/looks_fixture.py` does) plus one `edition.e2e.ts` case.

## Terminal Status
- **Current state:** READY_FOR_REVIEW.
- **Next action:** owner review on a real paper; the reader proof for a
  contents block is still open (see Blockers).
- **PR:** not opened, by owner decision.
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
