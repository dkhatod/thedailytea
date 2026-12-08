---
id: TASK-DK0278
title: "An unresolved block prints, or it is recorded as omitted"
owner: "Dhruv Khatod"
branch: ""
base: "dd484321b8202408f4fdfb6581a99ed3db9cc391"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every block an edition does not print is named in the plan as omitted, and every block it keeps is on a page.
`source = printed + excluded` holds in the accounting **and** every recorded `exclusion.unresolved` block can be found
on a printed page.

## Non-goals

- Changing which blocks are prompts (that is `TASK-DK0270`'s rule, landed).
- The banker or pacing (`TASK-DK0271`).
- The close page's existence: the trailing page with no ranges is the close page, by design.

## Definition

**Reading.** The measured round of 2026-11-11 exposed it, in `image-heavy` A4 only. The closing run is blocks 31–34.
The plan excludes block **31** (`excluded.closing-furniture`), records blocks **32 and 33** as `exclusion.unresolved`
— which is defined as *prints* — and names block **34** nowhere. No page carries 31–34: page 7 is the close page with
no ranges. So two blocks that the record says print do not, and one is silent. The manifest states it:
`accounting: image-heavy a4 excluded records 2, the ledger says 4` and `does not close against its source ledger`.

Shape-dependent, which is why it hid: **`image-heavy` phone prints 2 of the closing run**, A4 prints none. On
`long-read` the preserved blocks are absorbed by the piece before them and the accounting is `{source 9, printed 4,
excluded 5}` — consistent.

**Assumptions.** (1) "Unresolved" means kept and printed; if it cannot print, it is `omitted`, not unresolved. (2) A
preserved block cannot be lost because the segment it sits in produced no page. (3) `body.omitted` must fire when a
block is in no page and in no exclusion — that is its whole purpose, and it either did not run on this path or its
finding did not reach the manifest.

**Ambition.** Goal beyond the goal: no block leaves an edition without a record that names it — the same rule we enforce
for prompts, applied to the material we decided to keep.

**Rewritten ask.** Make the disposition total. A block in a closing run is either excluded with a code, printed on a
page, or recorded as omitted with a code and a reason — and assert the third case with `image-heavy` A4, where the
preserved blocks currently vanish.

**Falsifiers.**

1. `image-heavy` A4: every block of the closing run is on a printed page or in `exclusions`; `accounting.closing` is
   `source == printed + excluded` with `unresolved` counted as printed.
2. A synthetic payload whose closing run ends the item, and whose preserved blocks have no following piece to join:
   the blocks print, or `body.omitted` names them — a test asserts one of the two, explicitly.
3. `long-read` A4's accounting is unchanged at `{source 9, printed 4, excluded 5}` so the fix moves nothing that worked.
4. The manifest's round closes: no `does not close against its source ledger` for any snapshot.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Reproduce the `image-heavy` A4 loss from the artifact (blocks 31–34, page 7 empty).
2. Make the disposition total, in the trailer pass and wherever the accounting row is built.
3. Re-run one measured round and assert the four falsifiers.

## Progress
- <date>: <what happened, what was decided>

## Recall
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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
