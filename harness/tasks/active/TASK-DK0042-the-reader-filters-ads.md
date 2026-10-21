---
id: TASK-DK0042
title: "The reader filters ads like the paper"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

The reader (full-article view) hides ad and CTA blocks that survived ingest, so
it reads like the paper: no "Subscribe to ...", sponsor messages, platform link
lists, or cross-promo tails. The paper's measured layout and the stored body
are untouched.

## Non-goals

No change to the composer, the newspaper placement, the stored `item.body`, or
mark indices (ADR-0014 anchors marks to stored block indexes). No ingest
re-filtering of already-stored editions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** one pure, unit-tested filter shared by the reader and its
  tests; precision-first heuristics mirroring the ingest marker families plus
  the unlabeled CTA families found in real stored bodies; hidden blocks keep
  their stored indexes so marks and block ranges stay aligned.
- **Raw material:** stored bodies of the current editions (item_versions):
  "Velvet Noise is made possible by paid subscribers...", "Subscribe to The
  Ankler", "Like & Subscribe", "Subscribe now", "Sponsor a Newsletter", "If you
  enjoyed this, here are more of my essays related to writing:", "For more good
  posts every day, follow Casey's Instagram stories.", "The show launches next
  week... No. 1 on the Apple tech podcasts chart!...", "YouTube | Apple |
  Spotify | RSS", "A MESSAGE FROM OUR SPONSOR"; the ingest filter in
  `plugins/rss/rss/__init__.py` as the precision reference.
- **Method and tools:** TDD with Vitest on a new pure module
  `frontend/src/lib/reader/adFilter.ts`; ArticleReader skips the hidden indexes;
  render check of the affected articles in the browser.
- **Independent proof:** the Vitest suite (true positives from real stored
  blocks; a false-positive corpus of legitimate paragraphs mentioning
  sponsors/subscriptions mid-article must stay visible) and `make verify-fast`.
- **Rewritten ask:** hide ad and CTA blocks in the reader with a pure, tested
  block-level filter keyed on stored block indexes, without changing the
  paper's measured layout or the stored body.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Capture the real ad/CTA blocks from stored bodies into a fixture corpus.
2. Write the failing Vitest suite for `adBlockIndexes` (true + false positives).
3. Implement the pure filter; wire ArticleReader to skip hidden indexes.
4. Browser-check the affected articles; run verify-fast.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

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
