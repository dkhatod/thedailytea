---
id: TASK-DK0468
title: "Print minutes as fractions and state the minutes the paper holds"
owner: "Dhruv Khatod"
branch: ""
base: "78534dfac5e4024be496cd970a88b4aae36093ce"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

Every printed minute uses one quarter-minute formatter: `¾ min`, `4½ min`, `29¼ min`.
An item under a quarter prints no length. The cover masthead spells the reading minutes
the paper holds, from `edition.read`, and the critic refuses a decimal minute or a masthead
that disagrees with that ledger value.

## Non-goals

No new setting, no new dependency, no price change to selection or page geometry. The phone's
own cover grammar, the sealed corpus, ADR text, and other lanes' patches stay untouched.

## Definition

- **Assumptions and readings:** "Round to the whole minute" means halves upward in the
  masthead. "Under ¼ min prints no length" applies to any printed minute slot, including
  source lengths. The masthead states reading time only and reads the settled `edition.read`,
  not the sitting budget (ADR a10 §6d). The owner gave these rulings; no further owner answer
  was needed for routine choices.
- **Questions asked:** Q1 masthead key (`edition.read` vs `edition.sitting`), Q2 spelled check
  (keyed value vs a second parser), Q3 under-quarter scope (all minute slots vs printed cost).
  Asked OakNova on the curated swarm and in `harness-local/inbox/oaknova.md`. No answer arrived;
  I took the recommended, reversible option for all three and report it.
- **Beyond the ask:** The same formatter now prints the critic's mirror of the end panel, so
  the judge and the page cannot drift. The masthead carries its ledger key into the primitive.
- **Raw material:** ADR-0088 amendment 10 §1 and §6d, owner commit 997361cc, the composed
  fixture and open-corpus page plans (primitives, not model fields), and the r11 ledger probe.
- **Method and tools:** TDD at the consuming surface; `format_minutes` and `spelled_minutes`
  in the contracts; one registered critic rule; memguard for tests and corpus composition;
  ruff, Pyrefly, import-linter and `scripts/check_sizes.py`.
- **Independent proof:** The corpus probe counts decimal tokens and critic findings in 72
  freshly composed plans. The critic test injects a decimal and a wrong spelled word; both must
  fail. The mapping and badness tests must accept the new rule.
- **Rewritten ask:** Make every minute the reader sees come from one quarter-glyph formatter;
  spell the cover's reading minutes from the ledger; add one critic rule that refuses decimals
  and a false spelled value; prove it on a composed day and on 72 open-corpus plans.

## Budget

The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** A reader of the plan's printed primitives. No decimal minute may
  print; the masthead's spelled words must equal the ledger's reading minutes.
- **Plausible failure:** A second formatter survives in furniture or a critic report; the
  masthead keys the budget instead of the reading total; the critic sees only the model field
  and not the printed line.
- **Falsifier:** Scan every emitted primitive line; inject a decimal and a wrong spelled word
  into a composed plan and require the critic to refuse them; count findings on the corpus.

## Plan

1. Add one formatter and speller in `contracts/editorial.py`; use `LedgerNumber.display()` for
   the same glyphs.
2. Route every printed minute site (pieces, furniture words, desk contents, rows, blocks,
   critic mirror) through it. Key the spelled masthead to `edition.read` in `cover_words`.
3. Register one minute rule in the critic and its weight; red-test the composed day and the
   two broken cases; run the light gate and the 72-plan corpus probe.

## Progress

- 23 Nov: Read the brief, lane rules, ADR and owner commit; kicked off and asked Q1-Q3.
- 23 Nov: Red test written; one formatter, masthead and critic rule implemented; tests green.
- 23 Nov: 72 open-corpus plans recomposed and probed: 0 decimals, 0 critic findings.
- 23 Nov: Light gate run; report and patch written. Q1-Q3 answered by the reversible option.

## Recall

<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `harness-local/agent-workflow/evidence/minutes/patch.diff`
- `harness-local/agent-workflow/evidence/minutes/corpus-probe.json`, `probe.log`, `snapshot.log`
- OakNova report: `harness-local/inbox/oaknova.md` under `## Minutes — report`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Every printed minute uses one formatter | `cd /tmp/wt-minutes && grep -rnE ':g\}[^\n]*(min\|minute)' backend/app/curated --include='*.py' \| wc -l` | 0 remaining `:g` minute formats; `format_minutes` prints `29¼`, `4½`, `¾`, and `""` under a quarter | no rendering check of the browser's glyph shapes |
| The critic refuses a decimal minute and a wrong spelled masthead | `cd /tmp/wt-minutes && uv run pytest -q backend/tests/test_curated_printed_minutes.py` | 6 passed; injected `29.25 min` and `TWO MINUTE` each earn one `minute.*` finding | no sealed day and no judgment of whether the line reads well |
| The masthead reads the settled reading minutes, keyed to `edition.read` | `cd /tmp/wt-minutes && uv run pytest -q backend/tests/test_curated_ledger_contract.py backend/tests/test_curated_furniture.py` | 73 passed; cover masthead carries `edition.read`, not `edition.sitting` | the phone cover prints no masthead line (36 of 72 corpus plans); its design is separate |
| Open corpus prints no decimal minute and no ledger or minute finding | `cd /tmp/wt-minutes && uv run python harness-local/agent-workflow/evidence/minutes/probe_corpus.py` | 72 plans, 0 decimal minutes, 482 quarter glyphs, 0 findings; earlier r8 cache had 448 decimal minutes | no sealed corpus; text geometry not re-measured beyond the front-hash pin |
| The light gate passes | `cd /tmp/wt-minutes && uv run ruff check <owned files>; uv run ruff format --check <owned files>; uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'; uv run lint-imports; uv run python scripts/check_sizes.py` | ruff 0 errors, format 19 files clean, Pyrefly 0 errors, 13 import contracts kept, 0 size problems | other lanes' uncommitted patches were not merged into this worktree |

## Blockers

- None. Q1-Q3 had no manager answer by the time the work was done; the reversible options are
  recorded in Definition and the report.

## Terminal Status

- **Current state:** Implementation and evidence complete in `/tmp/wt-minutes`; not committed.
- **Next action:** Manager merges `patch.diff`, resolves the two shared one-line registration
  hunks with Grounds, and runs the full gate on the merged revision.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
