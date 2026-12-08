---
id: TASK-DK0256
title: "Split segments: where a story stops from the source's chrome"
owner: "Dhruv Khatod"
branch: ""
base: "92348f3e9f887b93e6bd916fbc29506065bc4caf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`segments.py` (1015 lines, budget 1057) does two jobs: **where a story stops** (boundaries, exclusions, identity,
 short blocks) and **what the source's chrome is** (sponsor runs, closing lines, the replacement block). Done means
 `chrome.py` holds the second, `segments.py` keeps the first, and no test changed.

## Non-goals

No change to a boundary, an exclusion, a sponsor decision or an identity. The sponsor *policy* is ADR-0068's
 and stays exactly as it behaves; this moves where its code lives.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The file is over the 700-line ceiling with a recorded budget, which the repo's own rule
  calls a design signal rather than a number to raise. I read the ask as "split by responsibility, with the tests as the
  oracle", not "reformat into two files": a move that changes an assertion is a behaviour change wearing a refactor's
  clothes.
- **Questions asked:** none needed — the owner approved the seam list after reviewing the six over-ceiling files. The order
  follows which file the next task touches, not size.
- **Beyond the ask:** a professional leaves the moved symbols' imports pointing where they always have: the source module
  re-exports what it moved (the `devices.py` precedent), so no other module's import changes and the split cannot ripple.
- **Raw material:** the file and its docstring, the tests that prove it, `scripts/check_sizes.py` with the recorded budget,
  and the consumer named in the seam table.
- **Method and tools:** move symbols, keep names and behaviour, re-export from the source module, run the suite, compare
  the artifact this task names, then check the sizes.
- **Independent proof:** the suite passing with **no test edited** (the diff proves it), the size gate showing both halves
  under 700, and the byte-identical artifact comparison in the proof section.
- **Rewritten ask:** turn the two jobs the file grew into into two files — `segments.py` (1015 lines, budget 1057) does two jobs: **where a story stops** (boundaries, exclusions, identity,
 short blocks) and **what the source's chrome is** (sponsor runs, closing lines, the r...

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the file's docstring and its tests; write the symbol inventory for each side of the seam here.
2. Create the new module with the moved symbols; re-export them from the source module so imports do not change.
3. Run the suite: it must pass **with no test edited**. If one fails, the seam is wrong — move the symbol back.
4. Compare the artifact named in the proof section (byte-identical, or the same findings).
5. `check_sizes`: both halves under 700; record the numbers.

## The seam

| moves to `chrome.py` | why |
|---|---|
| `_sponsor_run`, `_sponsor_label`, `_closing`, `replacement_block`, `_standalone_image` | source chrome: the copy and furniture a post carries that is not the story |
| `_section_title`, `_title_like` | the source's own scaffolding, used by both |

`segments.py` keeps `is_substantive`, `ShortBlock`, `short_blocks`, `Segment`, `Gap`, `Exclusion`, `Segmentation`,
`own_title` and the walk that decides boundaries.

## Proof

(1) the composition suite passes unchanged; (2) both files under 700 and `segments.py` under budget;
 (3) the four frozen snapshots' segmentation is byte-identical before and after (compare the contract JSON).
## Progress
- 2026-11-11: opened from the monolith review. Sponsor work keeps returning to this file; the seam is where it
 stopped returning to the story's side.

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
