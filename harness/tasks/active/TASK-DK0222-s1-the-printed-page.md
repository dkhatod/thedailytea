---
id: TASK-DK0222
title: "S1: the printed page is the witness"
owner: "Dhruv Khatod"
branch: ""
base: "cbab8513805eef519a3314a24b4d995d4479d9e1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Every claim the S1 slice makes about the printed page is computed from the pixels
that were drawn, and a claim that cannot be computed fails closed instead of being
typed by hand. One picture path with a legibility floor; a rendered page that may
not exceed its box; a capture that carries the hashes it was taken under; a gate
page generated from those captures; a page identity taken from its first printed
block.

## Non-goals

The reader (`frontend/`), the legacy composer pipeline, F2..F4, Playwright and
Docker. The manager does the visual gate; this task produces the numbers it reads.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read the ask as "delete the second authors": every
  place where a decision is recorded away from its evidence (CSS beside the plan, a
  typed caption beside a measurement, a page title beside its blocks, a note list
  beside the body) is the same defect. I chose to collapse duplicated structures
  rather than add checks to them. Two readings I had to settle: the legibility floor
  bounds *reduction*, never demands enlargement (a picture naturally shorter than the
  floor at the full column width prints whole and is named); and a deferral is a
  deliberate departure from reading order, so the ledger gets one narrow, structured
  exemption instead of a general tolerance.
- **Questions asked:** none needed — the owner answered the three blocking findings
  with decisions (pictures are content; the gate fails closed; legacy docs get a
  banner).
- **Beyond the ask:** the same collapse fixes 99 false ledger findings per snapshot
  that nobody had noticed, because the plan kept notes in a second list; and it
  classifies findings into blocking and recorded, without which "the gate exits
  non-zero" means nothing (it already exited non-zero on informational records).
- **Raw material:** the rendered DOM snapshots (`harness-local/slice/out/*/dom-*.json`),
  the three snapshot materials, `docs/studies/slice-s1.md`, and the measured numbers:
  long-read A4 p1 1502.2px against a 1122.5px box, image-heavy A4 p1 1613.1px, the
  phone 23.1px over on every page.
- **Method and tools:** red test first per item; `paginate`/`PageBox` unit tests; the
  browser as the judge via `scripts/slice/probe-dom.mjs` (CDP, no Playwright), with
  the drawn box compared to the declared box in `manifest.py`.
- **Independent proof:** the browser. A page's height and a picture's box are read
  from the rendered element, never from the plan; a stale plan hash, stale DOM,
  unbound capture or mismatched page count produces no gate page and a non-zero exit.
- **Rewritten ask:** Make each artifact the only author of its own claim: one picture
  path whose height is computed from the measured aspect and a legibility floor, one
  ordered body flow that the ledger and the DOM both walk, one capture that carries
  the hashes it was taken under, one gate page computed from those captures — and make
  every disagreement fail closed with the mismatch named.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. One picture path: `PageBox.picture_box` is the single home for the rule; the plate
   loses its private CSS and its second copy in the plan; a picture that cannot print
   at or above its floor defers with a record.
2. The page is the witness: the probe records the rendered box, the scroll height and
   the plan's page box; a page over its box by more than 2px fails the build.
3. Fail-closed provenance: a capture sidecar with the plan and surface hashes; a
   generated `gate.html`; no hand-typed number anywhere.
4. Identity comes from the printed material: a page is titled by its first body block;
   a mixed page records both segments; the ledger refuses a disagreement.
5. A disclosure prints once; the deck yields to the note.
6. The phone front carries the lead (the plate defers if it must).
7. ADR 0073, superseded banners, the study's measured before/after table.

## Progress
- <date>: <what happened, what was decided>

## Recall
### composition
`harness recall --domain composition --for TASK-DK0222`: RULE-006 (same fonts and
metrics in composition and rendering) and the inbox capture "a hand-written artifact
beside a measurement is not evidence" — the exact finding this task fixes; marked used.

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
