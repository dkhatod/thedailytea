---
id: TASK-DK0530
title: "The project-wide typecheck is green, with test-only typing fixes"
owner: "Dhruv Khatod"
branch: ""
base: "edcf98bbfda973276b84faa76631472b5f0dff5e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "tooling"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

`uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'`
prints `0 errors` over the whole repository, and every change that gets it there is a type
statement in `backend/tests/`. Behaviour, assertions and product code stay as they are.

## Non-goals

No product code (`backend/app`, `frontend/`) changes. No `# type: ignore`, no `cast` to silence
a real mismatch, no exclusion, no `xfail` or `skip`, no deleted or weakened assertion. No
`make verify-fast` / `verify-full`: the manager runs the closed gate. Not the two failures this
lane found and refused to bend (named under Blockers).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Zero errors" means the exact command above exits 0. "Test-only
  typing" means an annotation, a TypedDict, an import, a subclass or a narrowing assert — never a
  behaviour change. A test double that must satisfy a real interface becomes a subclass or a
  `model_construct` instance of the real contract, never a `cast`. Where a fixture dict is
  unpacked with `**` into a typed helper, a `TypedDict` states the keys once.
- **Questions asked:** None needed: the brief names the exact command and the rules, and the
  purchase is mechanical (annotate, do not bend). One question was answered by the tree itself:
  the lane's list named 5 files; the tip actually reported 82 errors in 12 files, so the work
  is the real list, not the summary.
- **Beyond the ask:** Two habits a reviewer would want anyway: (1) each fix states why, so the
  next reader sees that `url` is optional in `Picture` and the fixture's URL is the fact, not a
  cast; (2) two failures the pass exposed are proved pre-existing on a clean detached worktree at
  `edcf98bb` and named rather than silenced — a green typecheck must not hide a red paper.
- **Raw material:** The tool's own output (`pyrefly check .`, 82 errors over 12 files), each
  error's source line, and the contracts it reads: `contracts/blocks.Picture`,
  `contracts/picture_facts.PictureCapacity`, `contracts/page_plan.PagePlan`,
  `flow/choices.Composed`, `services/picture_passes.SubjectBudget`, `flow/page_keep.keeps_pages`.
- **Method and tools:** Per file: read the error, read the contract's declaration, then make the
  smallest true type statement (`TypedDict`, accurate `-> T`, `model_construct` stand-in,
  `Subclass(RealThing)`, `assert x is not None`). Re-check with
  `uv run pyrefly check backend/tests/<file>.py` after each file, then the whole command. Ruff
  check and format on the touched files. Each touched test file under
  `memguard.sh 2000 300 uv run --project backend pytest -q … -p no:randomly`.
- **Independent proof:** The compiler is the judge for the claim (exit 0 over the excludes), and
  pytest is the judge that the tests still test something (each touched file's pass count, no new
  skips). For the two reds, a clean `git coworktree add --detach /tmp/ty1-clean edcf98bb`
  reproduces them without this lane's diff, so the red is not the annotation's.
- **Rewritten ask:** Make `pyrefly check .` exit 0 by correcting type statements in
  `backend/tests/` only: a `TypedDict` for the fixture facts a helper unpacks, the true return
  type instead of `object` or `dict[str, object]`, the real contract type for a stand-in double,
  and a narrowing assert where a contract states `None`. Prove each touched file still passes, and
  name — do not bend — any failure whose cause is product code.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** `make verify-fast` runs pyrefly over the whole project; until this
  command exits 0 every lane's gate is red on files it did not touch.
- **Plausible failure:** An annotation that silences the checker and makes a test vacuous (a
  `cast`, an `Any`, a dict typed to the declared-but-wrong type), or a "fix" that changes what the
  test asserts.
- **Falsifier:** Run each touched test file (pass count must not drop and no skip appears), and
  grep the diff for `type: ignore`, `cast(`, `xfail`, `skip`. Both must come back empty.

## Plan
1. Read the real error list from the exact command (82 errors, 12 files) — the brief's 5-file
   summary was stale.
2. Per file: fix the type statement only. `TypedDict Facts` + one `CROP_CASES: tuple[Facts, ...]`
   for the two aspect sweeps; `url_of()` narrowing helper where `Picture.url` is optional;
   `_lettered() -> Picture`; `Page.model_construct` / `PagePlan.model_construct` for the paper
   stand-in; `OneDay` instead of `object`; `Box = tuple[float, …]` because a line height is a
   `TypePx` float; `walk(node: Primitive)`; `row: dict[str, Any]`; `Composed`/`Candidate` for the
   settle double; `_AlwaysAdmits(SubjectBudget)`; `dict[str, JsonScalar]`; two narrowing asserts.
3. Re-run the exact command to 0, ruff on the touched files, then each touched test file.

## Progress
- 2026-12-02: base `edcf98bb`. Command reported 82 errors / 12 files (not 7 / 5). All 12 fixed by
  type statements under `backend/tests/`. Final command: `INFO 0 errors`, exit 0.

## Recall
### 2026-12-02T17:30:16+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `lane/ty1` at base `edcf98bb`, 12 modified files under `backend/tests/` (uncommitted).
- Clean proof worktree: `/tmp/ty1-clean` (detached at `edcf98bb`).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The project-wide typecheck is green | `uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'` | `INFO 0 errors (586 suppressed, 140 warnings not shown)`, exit 0 | Nothing about the 586 suppressed or 140 warnings: they are the project's configured policy, unchanged here |
| Every fix is test-only | `git diff --stat` | 12 files, all `backend/tests/`, +98/-43 | Nothing in `harness/bin`, `scripts/edition_reel`, `frontend` was examined: they were already clean |
| No silence, no behaviour change | `git diff \| grep -E '^\+.*(type: ignore\|pyrefly: ignore\|cast\(\|xfail\|skip)'` | empty | An annotated-but-untested branch inside a test double; no such branch was added |
| Each touched file still tests what it did | `pytest -q backend/tests/<file> -p no:randomly` per file | 30, 22, 10, 12, 13, 4, 5, 4, 3 passed; `test_curated_release_page_land` 5/6 and `test_curated_pairing_reading_page` 1/3 and `test_curated_page_compositions` 3/4 | The 4 failures, proved identical on a clean `edcf98bb` worktree |
| The reds are not this lane's | `git coworktree add --detach /tmp/ty1-clean edcf98bb` then the same pytest | same 1 failure, same 2 failures, same 1 failure | Whether another lane already owns them: the brief says name, not fix |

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
- Four pre-existing failures outside this task's scope, reproduced at `edcf98bb` on a clean
  detached worktree: `test_curated_release_page_land.py::test_a_counted_minute_never_prints_as_an_anime_runtime`
  (no "29 min" line survives the continuation), `test_curated_pairing_reading_page.py` two of three
  (reading pages print other items on the real nights), `test_curated_page_compositions.py::test_only_the_composed_desk_s_pages_move`
  (desk pages move against the baseline). They need an owner; this lane refused to bend them.

## Terminal Status
- **Current state:** The exact pyrefly command exits 0; the lane is unlanded on `lane/ty1`.
- **Next action:** The manager runs the closed gate (`make verify-fast`); the four pre-existing
  reds above need an owner.
- **PR:** none (this lane does not open one)
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
