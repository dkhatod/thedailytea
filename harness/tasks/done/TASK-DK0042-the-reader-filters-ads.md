---
id: TASK-DK0042
title: "The reader filters ads like the paper"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-31"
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
  their stored indexes so marks and block ranges stay aligned; a picture the
  composer folds into a `rule` (a banner strip such as `Plaid-Mock--1100x100`
  or a `1503x65` divider) is hidden too, because the reader has no measurement
  and would otherwise inflate it to the column measure; a block the reader has
  already marked always prints, so no highlight disappears under the filter.
- **Raw material:** stored bodies of the current editions (item_versions):
  "Velvet Noise is made possible by paid subscribers...", "Subscribe to The
  Ankler", "Like & Subscribe", "Subscribe now", "Sponsor a Newsletter", "If you
  enjoyed this, here are more of my essays related to writing:", "For more good
  posts every day, follow Casey's Instagram stories.", "The show launches next
  week... No. 1 on the Apple tech podcasts chart!...", "YouTube | Apple |
  Spotify | RSS", "A MESSAGE FROM OUR SPONSOR"; the image URLs the same bodies
  carry (`Plaid-Mock--1100x100---21-.png`, `..._1503x65.png`,
  `floating_linebreak_600px-1.png`, `..._1500x1987.png`); the ingest filter in
  `plugins/rss/rss/__init__.py` as the precision reference; the composer's own
  picture classification, `page_contract.figure_kind`.
- **Method and tools:** TDD with Vitest on a new pure module
  `frontend/src/lib/reader/adFilter.ts`; ArticleReader skips the hidden indexes;
  render check of the affected articles in the browser.
- **Independent proof:** the Vitest suite (true positives from real stored
  blocks; a false-positive corpus of legitimate paragraphs mentioning
  sponsors/subscriptions mid-article must stay visible; render tests in
  `article.render.test.ts` that the surface hides the blocks and keeps a marked
  one) and `make verify-fast`.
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
- 2026-10-21: the pure filter and its unit suite landed, but step 3's wire-up
  did not: nothing imported `adBlockIndexes`, so the reader still printed every
  ad block. Found while answering "why do the ads show in the reader and not in
  the paper?".
- 2026-10-21: added the picture rule. The composer already refuses to inflate a
  strip (`figure_kind`: aspect >= 6 is a `rule`, drawn as a thin line at a
  quarter of the column), and a brief or rail entry prints text blocks only, so
  a `Plaid-Mock--1100x100` banner is invisible in the paper. The reader drew it
  through `Media` at full width. `adBlockIndexes` now hides an image block whose
  alt names an ad, or whose size (stated, or read from the last path segment)
  makes it a strip at aspect >= 8, or whose name says divider/linebreak. The
  threshold is stricter than the composer's 6 on purpose: the reader has no
  measurement to fall back on, so a 6:1 illustration must stay.
- 2026-10-21: wired `ArticleReader` (`isHidden`), keeping the stored index on
  `data-block-index` and printing any block the reader has marked.
- 2026-10-21: render tests cover the hidden ad blocks, the surviving prose false
  positives, and the marked-block exception. `npx vitest run src/lib/reader`
  (137 passed), `npm run test` (72 e2e passed), `npm run check` (0 errors).

## Recall
### 2026-10-21T12:53:04+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-10-21T12:53:06+00:00 rendering: INBOX
### 2026-10-21T12:53:06+00:00 layout: INBOX, INBOX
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
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/reader
  result: pass (12 files, 137 tests)
- kind: command_ran
  command: cd frontend && npm run check
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (72 tests)
- kind: file_exists
  path: frontend/src/lib/reader/adFilter.ts
- kind: criterion_met
  criterion: the reader hides ad and CTA blocks that survived ingest
  evidence: src/lib/reader/adFilter.test.ts and src/lib/reader/article.render.test.ts
- kind: criterion_met
  criterion: the paper's measured layout and the stored body are untouched
  evidence: no backend or schema change; adBlockIndexes returns indexes and renumbers nothing
- kind: criterion_met
  criterion: a mark keeps its block visible
  evidence: article.render.test.ts "keeps a hidden block visible when the reader has marked it"

## Blockers
- none

## Terminal Status
- **Current state:** the filter is wired into the article reader and both the
  pure and the render suites pass. The composer, the stored body and the paper
  are unchanged.
- **Next action:** review the two thresholds (aspect >= 8, the tail-zone 40%)
  against a fresh edition, then run `make verify-full`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
