---
id: TASK-DK0495
title: "Give the owner a calm morning review instrument"
owner: "Dhruv Khatod"
branch: "lane/morning-review"
base: "f2d8189db5fbb78b42c803a7fbdc49999e59ac00"        # lane/nightly-export after the TASK-DK0507 commit
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Done means one calm page per 05:30 morning opens with one command, shows every A4 spread at 100% with its mark, the editor's product-word reasons, critic flags, hidden predictions and the printable-morning counter, and accepts an append-only marks JSON. The first unattended morning after the manager lands the commit, a fixture-plan rendering test, and the owner's timed marking session judge it.

## Non-goals

No backend code or frontend edit, no new dependency, no reel-composition change, no second cut-truth renderer, no launchd change, and no verify-fast or verify-full in this lane. The manager granted words.json rows and one manifest field.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** One morning is one 05:30 export. A spread is two consecutive A4 pages in page order. A morning is printable only when every spread is PRINT. Marks are append-only JSON versions. Static fallback shows all reading content except mark buttons.
- **Questions asked:** KICKOFF asked five questions; the manager ruled in RULING-KICKOFF.md. DESIGN added D1 flag wording, D2 port and D3 geometry; RULING-DESIGN.md chose words.json rows, port 4181 and the approved mock geometry.
- **Beyond the ask:** Make the marks an outside judge that later calibrates the critic, with predictions sealed until submit and a byte-stable rerun.
- **Raw material:** BRIEF.md, THE-PAINTING.md §VISUAL SELF-REVIEW, mixed.html house frame, the nightly A4 plans and PNG grids for 28–29 November, words.json reason text, launchd plist, nightly_export.py and reel.py at the named worktrees.
- **Method and tools:** Stdlib rendering and http.server, real plan JSON fixtures, focused scripts tests, 100% PNG self-review, focused checks only. Run long work under a short timeout and the heavy lock.
- **Independent proof:** The first unattended morning after landing, a fixture test with zero raw codes, a round-trip marks POST, and the owner's timed marking session. No self-grade.
- **Rewritten ask:** Build the morning page from the real reel outputs, keep marks as append-only data, hide predictions until submit, and prove the page calm, exact and unattended on real mornings.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner marks one morning in two minutes; later the marks become the engine's outside judge.
- **Plausible failure:** Raw codes or uuids reach the page, a spread is a thumbnail, marks overwrite history, predictions show early, or the 05:30 job fails unattended.
- **Falsifier:** A fixture test asserts product words and zero raw codes; a POST round-trip reads back the same marks; a second render differs only in timestamps; the 100% PNG passes a hostile proofreader.

## Plan
1. Resolve KICKOFF questions and commit the untracked nightly job files without behaviour edits.
2. Hand over DESIGN.md before any product file edit; build only the approved design.
3. Build the page, capture endpoint and focused tests; run the smart checks.
4. Record EVIDENCE with the real morning page, test output, literal list and timing.

## Progress
- 2026-11-30: KICKOFF facts re-verified; harness task created; no product edit yet.
- 2026-11-30: DESIGN packet, 100% real-data PNG mock, reason-word census and self-review written; awaiting manager ruling. No product edit yet.
- 2026-11-30: BUILD approved with the art change. Nightly files committed at f2d8189d; builder, words, marks, server and tests committed at 5c427600. The real 29 Nov page was built, a timed five-spread pass took 1584 ms, and focused checks passed. No launchd job touched.

## Recall
### 2026-11-30T05:05:46+00:00 deployment: INBOX, INBOX
### 2026-11-30T05:05:48+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
### 2026-11-30T05:05:51+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree `/Users/dkat/Documents/cs/thedailytea-wt/morning-review`, branch `lane/morning-review`, HEAD `5c427600`.
- Durable page: `/Users/dkat/Documents/cs/thedailytea/harness-local/evidence/morning-review/2026-11-29.html`, `.static.html`, `data/2026-11-29.json`, nine native crops under `pages/2026-11-29/`.
- Lane evidence: `harness-local/agent-workflow/evidence/morning-review/{EXIT-KICKOFF,RULING-KICKOFF,DESIGN,SELF-REVIEW,RULING-DESIGN}.md` and `mock/REVIEW-FINAL-2026-11-29.png`, `mock/REVIEW-FULLSIZE.html`, `mock/timed-pass-{marks,response,server.log}`.
- No PR opened; the manager owns landing into the live nightly worktree.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Reel plans are A4 frame files, not the capture bundle. | `python3` over `day-2026-11-29-a4.json` | 9 pages, 556 findings, 0 printed_bodies | No claim about a later morning. |
| The real 29 Nov page builds unattended from the reel. | `python3 scripts/morning_review/build.py --morning 2026-11-29 --reel <nightly reel>` | `review: ...2026-11-29.html (5 spreads, 9 pages)`; no dev words or codes in visible HTML | The 05:30 launchd path is not yet landed. |
| Product words cover every code on the page. | `python3 -m unittest discover -s scripts/tests -p 'test_morning_review_*.py'` | 11 tests pass; 24 new reason_text rows added as one block; zero raw codes | Owner wording of the new sentences is untested. |
| Marks append and predictions stay sealed. | serve POST round-trip + GET assertion in the focused tests | 5 POST versions, first file byte-unchanged, GET shows no scores | No owner mark session yet. |
| The page can be marked quickly. | `timed_pass.mjs` against 127.0.0.1:4181 with 9/9 images and loaded font | 1584 ms for five automated spread marks | Owner's reading time and judgement are not proved. |
| Rebuild is byte-stable. | two `shasum -a 256` runs around a rebuild | both `c16613ce0cb9d8e92ddbbc4f7b0e9dc6a33c8f552705e15281a52c9b7027f73f` | Stability after marks land is not claimed. |
| Focused checks pass. | ruff, ruff format --check, pyrefly, check_sizes, node --check | all pass; `size: 942 files, 9 over ceiling, 0 problem(s)` | No verify-fast/full was run in this lane. |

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
- The live nightly-export worktree still runs the pre-change exporter. The manager must land commit `5c427600` there for the first unattended morning; the hard target is re-dated accordingly.
- `backend/tests/test_curated_dev_review.py::test_house_corpus_readers_get_independent_copies` fails at base `f2d8189d` in a clean detached worktree; pre-existing and out of scope.

## Terminal Status
- **Current state:** BUILD complete; EVIDENCE exit delivered; task ready for the manager's review.
- **Next action:** Manager lands `5c427600` in the live nightly-export worktree, then the owner marks the first unattended morning.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
python3 -m unittest discover -s scripts/tests -p 'test_morning_review_*.py'   # 11 pass, 1.52 s
uv run python -m unittest discover -s scripts/tests -p test_nightly_export.py # 10 pass, 0.00 s
uv run pytest -q backend/tests/test_curated_dev_review.py backend/tests/test_curated_critic_readings.py backend/tests/test_curated_body_cut.py # 56 pass, 1 skipped, 1 pre-existing fail
uv run ruff check scripts/morning_review scripts/nightly_export.py scripts/tests/test_morning_review_*.py # pass
uv run ruff format --check scripts/morning_review scripts/nightly_export.py scripts/tests/test_morning_review_*.py # pass
uv run pyrefly check scripts/morning_review scripts/nightly_export.py scripts/tests/test_morning_review_*.py # 0 errors
node --check scripts/edition_reel/shoot.mjs # pass
uv run python scripts/check_sizes.py # 0 problems
```
