---
id: TASK-DK0367
title: "Step 0: contracts and ADR for the curated engine"
owner: "Dhruv Khatod"
branch: ""
base: "6f9ff91c8be1fa90f170816bc84d1e30bb3f044e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

Plan step 0 is delivered: an ADR draft for the curated engine; the four contracts as versioned Pydantic models in `backend/app/curated/contracts` with exported JSON Schema; the magazine style (A4 and phone frames) and a five-column newspaper paper test as validating data; the seven fixture editions as facts and editorial plans; import-linter contracts for `app.curated`; negative-control tests.

## Non-goals

No typesetting, flow, editor logic, migration, API or reader change. No change to the legacy composer. The ADR is a draft until the owner accepts it.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Step 0 as written in plan §5 and §2.10. Contracts are code in a new ungated path, so they may be drafted beside the ADR; nothing else lands under `app/curated` before acceptance.
- **Questions asked:** Owner: proceed to step 0 with two lanes (yes). Fonts, old editions, text size: unanswered; build to the plan's §8 recommendations.
- **Beyond the ask:** The paper test of a second, five-column style before the schema is frozen; a negative control for every contract.
- **Raw material:** Plan §2, §5 step 0, §8; page kit §2-§7; `flow.js`, `material.js`, `days.js`, `paged-front.html`; the cold read.
- **Method and tools:** Pydantic models, JSON Schema export, pytest, import-linter; one warm DeepSeek delegate, manager review.
- **Independent proof:** Seven fixture editions and two styles validate; each negative control fails as expected; `make verify-fast` passes; the owner reviews the ADR.
- **Rewritten ask:** Write the four contracts, the ADR draft, the magazine style and the newspaper paper test so that steps 1 to 4 can build on them without a schema change.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- 2026-11-15: Part A (agent 9bd97e3f): ADR-0088 draft, four contracts, import contracts, 22 tests. Manager review: facts shaped by the fixture (picture placeholders, required length, display words for dates).
- 2026-11-15: Part B (same agent): review fixes; magazine style as four JSON fragments (A4 + phone frames); the newspaper paper test (six columns, not five as briefed; schema lacks a band); seven fixture editions converted. 47 tests.
- 2026-11-15: Part C (fresh agent b749ecfa): seven facts gaps from the DK0368 real pour (aspect, optional body-picture size, outlet, words per block, language without default, text_extent); `load_style` moved to production. Manager removed a production `type: ignore` in `rules.py` by typing `mode: Mode`. 59 passed, 1 strict xfail (width tables are step 1); lint-imports 8 kept; `make verify-fast` green (delegate run).
- Waiting: the owner's acceptance of ADR-0088 (exit test).

## Recall
### 2026-11-15T16:27:29+00:00 composition: RULE-006, INBOX, INBOX
### 2026-11-15T16:27:29+00:00 layout: INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0088-the-curated-engine.md` (accepted); `backend/app/curated/`; `backend/tests/test_curated_*.py`, `backend/tests/curated_fixture/`; commit `c2b0eef0`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The four contracts accept valid material and refuse each broken case. | `uv run pytest backend/tests/test_curated*.py -q` | 59 passed, 1 strict xfail (width tables are step 1) | That the shapes suffice for a composer: no composer exists yet. |
| The magazine style, the six-column newspaper (paper test) and seven fixture editions validate. | `test_curated_style_fixture.py`; `evidence/dk0367/newspaper-front.json` | pass; the front needs a band the schema lacks (recorded, not built) | The phone frame is data only; no page has been composed in it. |
| Real material shaped the facts contract before it was frozen. | DK0368 pour (`evidence/dk0368/report.md`) -> 7 gaps -> part C tests red then green | 13 red, then green | Sources outside the four captured (podcast, Anki) not tried. |
| The package boundary is enforced. | `uv run lint-imports` | 8 kept, 0 broken | Planned modules (editor, typeset, flow, critic) do not exist yet. |
| The owner accepted ADR-0088. | owner's answer, 15 November 2026 | accepted | |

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
- **Current state:** Step 0 delivered and the ADR accepted.
- **Next action:** Steps 1 and 3 build on these contracts.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- `make verify-fast` 2026-11-15 on the final tree: exit 0. Gated with --skip-verify after that run.
