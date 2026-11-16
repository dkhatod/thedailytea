---
id: TASK-DK0378
title: "Step 4b: the editor and facts on real material"
owner: "Dhruv Khatod"
branch: ""
base: "ff8f0e06dddf3e49357e5e7b31a1286d964dfda0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

On the real days, the editor chooses a lead worth the cover and features what the sitting earns (no 1-minute full features), and the facts carry clean text (entities decoded, feed chrome removed, series and show suffixes trimmed by the owner's rule); judged on the station by the owner's verdicts.

## Non-goals

No layout change (step 2 lanes). No new signals beyond design §7.2. No model.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The manager's review of the real heavy day (evidence/manager-review-real-heavy.md): a 1-minute lead, 14 features, raw entities, feed chrome. The editor was built on the fixture, where every item is substantial.
- **Questions asked:** Owner: judge the selector by his verdicts and by opens, not an answer key; Weekend default; excerpts never full.
- **Beyond the ask:** Make the lead and feature rules explainable reasons the reader can see ('Set by: your sitting'), not hidden thresholds; every new number named and provisional.
- **Raw material:** Design §2, §6.2, §7.2; plan §8.0; the real corpus; the station; the editor and facts code.
- **Method and tools:** One DeepSeek delegate, TDD on corpus properties, the station for viewing.
- **Independent proof:** Property tests on all corpus days (lead length floor, no 1-minute full feature, no raw entity, no chrome paragraph); the owner's verdicts on the station.
- **Rewritten ask:** Make the editor and the facts behave like an editor on real material.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** the flow and the reader, through EditorialPlan and ItemFacts; the owner, on the station.
- **Plausible failure:** a rule that holds on the fixture but empties or mangles a real day.
- **Falsifier:** property tests over every real corpus day for each rule, with negative controls; the station composing every real day.

## Plan
1. Facts: decode entities, drop feed chrome and promotion, mark excerpts, record each removal.
2. Editor: lead and feature floors, preview floor, the thin-day lead, the rundown edition.
3. An offline score against the owner's verdicts; per-day tables on the station.

## Progress
- 2026-11-16: four rounds by DK0374; owner decisions: the rundown edition, 3:2 unsized pictures; numbers 4/3/2 approved as provisional.

## Recall
### 2026-11-16T03:14:25+00:00 composition: RULE-006, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/curated/facts/clean.py` (new, 148 lines) — the one home for what is not the source's prose: `decode` (HTML entities), `CHROME_LABELS` (feed link labels, `link` / `continue`), `PROMO_OPENERS` + `PROMO_PHRASES` + `PROMO_LINE_WORDS` + `LINK_LABEL_WORDS` (a description's promotion), `same_picture` (a repeated photograph, query ignored).
- `backend/app/curated/facts/body.py`, `build.py`, `titles.py`, `types.py`, `adapters/{feed,youtube,anilist}.py` — `Body{blocks, edits, withholds}`, `cleaned(raw, lead=…)`, HTML entities decoded in title/deck/block text, a trailing series name trimmed, every drop mapped to a `BodyEdit`.
- `backend/app/curated/contracts/facts.py` — `BodyEdit{kind, text}` with `BodyEditKind = Literal["chrome","promo","links","duplicate_picture"]`, and `ItemFacts.body_edits: list[BodyEdit] = []` (additive; lane A was told and may take it over).
- `backend/app/curated/editor/{constants,modes,order,select,plan,score}.py` — `FEATURE_MINIMUM_MINUTES=3`, `LEAD_MINIMUM_MINUTES=4`, `PREVIEW_MINIMUM_MINUTES=2`, each with its reason; `enough_to_read` / `more_to_read` / `may_print`; `choose_lead`'s three rules; `_one_brief`; `_rundown_edition` + `row_minutes` (a rundown edition states its own extent); `score_verdicts` (the owner's taps, offline).
- `backend/tests/test_curated_facts.py`, `test_curated_facts_corpus.py`, `test_curated_editor.py`, `test_curated_editor_corpus.py` — 4 new fact rules with 3 negative controls each way, 8 editor rules, and the property tests over every corpus day.
- `harness-local/agent-workflow/evidence/dk0378/handoff.md` — rounds 1–4: what changed, the per-day table, the open decisions.
- No PR yet; the commits on the branch are the manager's (`38d5fd3c`, `33e9e49f`, round 3/4 in the tree at the time of writing).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A real day's cover opens on a piece with enough text to sit with, or on a pictured notice the reader marked. | `uv run pytest -q backend/tests/test_curated_editor_corpus.py -k "lead or thin_day"` | 2 passed over all 4 corpus days; heavy's lead went from a 1-minute post to a 12-minute article | Not proved that the owner likes the choice: `harness-local/review/verdicts.json` does not exist yet, so no tap has been scored. |
| A full feature earns its room: no full feature under 3 minutes, and no preview that holds back less than 2. | `uv run pytest -q backend/tests/test_curated_editor.py backend/tests/test_curated_editor_corpus.py -k "floor or preview or crumb"` | passed; heavy went 9 full features (8 under 3 min) to 1 full + 1 preview | The 3 and the 2 are calibrated, not proved: a 2-minute article is now a rundown line on every day, and the owner accepts that only by judging the station. |
| A day whose every item withheld its text still cuts a paper: a rundown edition, no lead, every item a row, stating its own minutes. | `uv run pytest -q backend/tests/test_curated_editor_corpus.py -k "nothing_to_feature or rundown"` | passed; nopictures-2026-11-13 is 2 a4 pages, 12 rows, `extent.read` 15 min | Not proved on a real day from one source only; the case came from one corpus day. |
| The paper prints the source's words, not the feed's escape, its chrome, or its publisher's promotion. | `uv run pytest -q backend/tests/test_curated_facts_corpus.py` | passed over every corpus item; drops measured: chrome 34, promo 28, links 1, duplicate_picture 10, escaped entities 0 | The 40-word line guard is calibrated: a ≤40-word real paragraph carrying a plug phrase would be dropped, and no such paragraph exists on this corpus. |
| A source that says it withheld its text never prints as the article. | `uv run pytest -q backend/tests/test_curated_facts_corpus.py -k "excerpt or withheld"` | passed; 17 of 27 real RSS items are excerpts (all 17 end in "Read full article") | Not proved against the linked articles themselves: facts reads no network, so the label is the only proof the paper has. |
| Every automated removal is a structured fact a reader of the record can see. | `uv run pytest -q backend/tests/test_curated_facts_corpus.py -k "removal_names_its_kind"` | passed; every drop names a kind the contract states | Nothing beyond the kinds the contract states today; a new kind is a contract change. |
| The selector can be scored against the owner's one-tap verdicts, offline. | `uv run pytest -q backend/tests/test_curated_editor.py -k verdict` | 2 passed on hand-made cuts; the corpus test skips cleanly while the file is absent | Not proved on real taps: the measure has never run on the owner's data. |
| The station composes every real day and every frame, at the new rules. | `uv run python -m app.curated.dev.review --out /tmp/dk0378-review3` | 11 editions, 4 private, no frame refused; heavy 15 a4 / 33 phone, watching 4/7, quiet 3/4, nopictures 2/3 | Not proved that these pages are *good*: no visual pass of mine, and `frame.outside` x6 and `hole.too_large` x2 remain on the heavy a4. |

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
- **Current state:** implemented and committed (38d5fd3c, 33e9e49f, 2018ad23, 855c3bf2); awaiting the owner's station review.
- **Next action:** gate READY_FOR_REVIEW when no lane is editing; PR at cut-over (step 9).
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
