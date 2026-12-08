---
id: TASK-DK0562
title: "Make story links reliable and deduplicate videos"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal

Make story headings, including More, act on the material available and prevent duplicate videos in editions.

## Non-goals

Do not scrape full article content, redesign the reader, or run repository gates.

## Definition
- **Assumptions and readings:** Textless Google News stories should open their source; stories with readable content should remain readable. Diagnose other broken headings before choosing their action. A duplicate video means the same underlying video, not merely a similar title.
- **Questions asked:** The owner requests source links, reliable headings, and no duplicate videos; source-specific edge cases will be resolved from real data before proposing behavior.
- **Beyond the ask:** Establish an action and identity contract that works for future sources, without source-specific reader patches.
- **Raw material:** The reported edition, actual story records and page plans, reader event handlers, source identity, existing tests and invariants.
- **Method and tools:** Reproduce in the real reader, trace data across boundaries, write focused failing tests, and implement the smallest shared fix.
- **Independent proof:** Targeted regression tests and real-reader interaction for representative article and video cases; do not run gates per owner instruction.
- **Rewritten ask:** Make every story offer a usable action appropriate to its content, and print each underlying video once, with evidence across real consumers and source types.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Readers can activate story headings and see each video once.
- **Plausible failure:** A URL exists but is dropped or blocked in a rendered headline; deduplication only works for one source URL spelling.
- **Falsifier:** Real reader interaction and focused regression tests for empty and readable content, equivalent video URLs, and distinct videos.

## Plan
1. Reproduce the supplied edition and trace item actions and repeated IDs.
2. Fix form consumption and story actions with focused failing tests on newly generated editions; add no compatibility for historical dev editions.
3. Verify real reader interactions and targeted tests. Do not run gates.

## Progress
- 2026-12-06: Real edition 1 page 28: the reported title is an item-bound body primitive, not a heading. More pages 30–31 likewise emit body text for titles. The reader only accepts heading or data-title handles.
- 2026-12-06: YouTube pages 26 and 27 repeat five picture item IDs and source images. A separate wall adapter bug returns an empty seated set even when it drew pictures; a direct test failed before the fix and passes after it. Two focused form composition tests pass. Need prove this is the reported edition path and that full composition no longer duplicates items.
- 2026-12-06: Owner requires More titles to use the same reader or external landing rule as other stories. Google News links are present in the edition, but the edition payload omits text-extent and source-plugin metadata. Do not infer unavailable content from an omitted hydrated body.


- 2026-12-06: Owner says this is a development database. Do not add legacy page-plan compatibility or migrations; regenerate editions for proof.

- 2026-12-06: The generic block renderer now marks an actual item title slot as a title independently of its type style. A grouped-source label does not become a false item link. Focused tests show a second data-only block and a composed More page carry the correct semantics; 26 focused block/wall tests and 14 reader-control tests pass. Real new-edition interactions and Google News landing remain unproved.

- Owner decision: Place a story once in editorial content across sources and sections. Contents, More references and genuine continuations may refer to it. A source may declare that its item opens on the source site; otherwise use the reader, retaining media platform destinations.

- Owner approved ADR-0145: exact stated HTTP(S) address plus comparable title merges cross-source copies; different titles or addresses do not merge by that rule. Tests prove the same mechanism for video and article, a transitive identity chain, structured reasons, and the actual composed paper. Contents/More and continuations may refer to an item.
- ADR-0144 is draft pending explicit approval: a plugin can state `open_at: source`. The edition read projects it without article bodies; the frontend uses the common landing action. A disposable, migrated Postgres test composed and read a curated edition successfully. Destination changes enter the stable content hash so a source refresh appends a version. Focused source, hash, API and frontend tests pass.
- Remaining: prove freshly ingested Google News source and reader interaction; investigate the pre-existing story-grouping failure (the ALSO member returns to More even with our title semantic change disabled); inspect the newly generated paper and deduplication. Do not claim the broad composition suite is green.

- Story-grouping investigation: the principal has `mode=full` but `cut=None`. Removing the reading-front cut filter makes a page but does not restore its ALSO line; that experiment was reverted. The existing grouping test still fails, including when the title-role change is disabled and when the committed style fragments are used. Do not assert a root cause or change its expected result without further evidence.

- The old development worker j98 stopped intentionally after it had completed its earlier compose. The controlled A4 and phone band screenshots and source-ownership inspection were recorded in TASK-DK0561/0563 before that restart. A replacement worker is running.
- The focused settings/source-action tests pass (25 tests). The existing story grouping assertion still fails in isolation; disabling the title-role change and testing with committed style fragments did not remove it. A tentative reading-front change did not fix it and was reverted.

- The fresh-paper browser wait j103 timed out because replacement worker j102 had failed to start without root configuration. The same browser subsequently reached edition 2 after worker j104 was launched from the repository root. This is not yet evidence of fresh Google News ingestion or a successful headline click.

- The old ALSO test failure was a stale test assumption, not a current layout defect: `feature_sections.py` deliberately returns ALSO members to More under the owner's D59 reading-page rule. The test now explicitly injects an ALSO line, proves it is counted once, then injects a second editorial row and proves `once.twice` fires. The focused test passes without changing production layout.

## Recall
### 2026-12-06T21:51:16+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-06T21:51:16+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
