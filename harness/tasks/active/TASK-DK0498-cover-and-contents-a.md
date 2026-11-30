---
id: TASK-DK0498
title: "Cover and contents a reader cannot put down"
owner: "Dhruv Khatod"
branch: "lane/cover"
base: "4df1a05b"        # lane/integration pin from the brief; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

Adapt the six cover families and the contents to the house frame in mixed.html. On five real days, A4 and phone, one lead owns the front, the contents tells the truth, and no dev prose, duplicated line or event lead reaches the reader.

## Non-goals

No POSTER family, no new cover study, no edits to tokens, News/Watching/More bodies, or the shared checkout. No change to the paper's item selection outside the cover and contents.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** mixed.html is the floor for one lead, its own picture, three also-today lines and an exact contents; covers.py chooses the family, so 'anatomy as data' means typed style rows read by the drawing code. The photo lead wins only when its own picture can carry the cover.
- **Questions asked:** Three forks at KICKOFF: ownership of the drawing module cover.py, the event-lead guard's home, and phone scope. See evidence/cover/EXIT-KICKOFF.md. Reversible choices use the recommendation there until ruled.
- **Beyond the ask:** make the family's anatomy and choice rule style rows, so the next day or Look needs data, not a new Python branch.
- **Raw material:** mixed.html and the two real-nightly cover/contents PNGs at 100%; covers.py, contents.py and their style rows at 4df1a05b; real days 2026-11-28/29, nopictures-13, heavy-14, fullstory-16.
- **Method and tools:** TDD on the chooser and contents falsifiers; typed style rows; the product compose path and scripts/edition_reel/loop.py; native-size crops; three self-review passes plus hostile proofreader.
- **Independent proof:** focused tests beside the base result, route table from the composed plans, pixel crops proving the lead prints, and five-day A4/phone frames beside mixed.html.
- **Rewritten ask:** repaint the front as one typographic event and a truthful contents, driven by typed style rows and real facts, then prove it on five real days in both frames.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the reader of the morning A4 or phone edition sees one lead and a contents that matches the printed paper.
- **Plausible failure:** a wall of numbered headlines passes tests; events lead; a reason sentence prints; a contents page number stays 0.
- **Falsifier:** route table and text assertions on five composed days, including no-pictures and heavy days, beside the same probes at base; a pixel crop shows the target lead on the shot page.

## Plan
1. KICKOFF: read the references at 100%, list base facts and ask the three forks.
2. DESIGN: packet with typed rows, caller census, route table and falsifiers; wait for approval.
3. BUILD: red tests, smallest approved change, native-size loop proofs and three self-review passes.
4. EVIDENCE: claim/evidence/not-proved beside base, owner line where needed, harness gate with focused commands.

## Progress
- 2026-11-30: worktree thedailytea-wt/cover at lane/integration@4df1a05b; task opened; references viewed at 100%.
- 2026-11-30: KICKOFF ruled (Q1 A, Q2 A as data, Q3 A). DESIGN packet delivered: `evidence/cover/DESIGN.md`, `SELF-REVIEW.md`, `EXIT-DESIGN.md`. Base verifier `checks=30 failures=0`; five days × two frames shot; no product edit.

## Recall
### 2026-11-30T08:02:44+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-30T08:02:44+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Worktree `thedailytea-wt/cover`, branch `lane/cover`, rebased onto `lane/integration@75e12581`; commits `96b835c2` (first round) and `d03bd046` (rebase round).
- `docs/adr/0088-amendment-27-one-front-one-lead.md` (draft; manager accepts at merge).
- New modules `flow/furniture/cover_cast.py`, `flow/furniture/contents_extras.py`; new falsifier `backend/tests/test_curated_front.py`.
- Evidence: `harness-local/agent-workflow/evidence/cover/{EXIT-KICKOFF,DESIGN,EXIT-DESIGN,EXIT-CHECKPOINT,EXIT-EVIDENCE,EVIDENCE-2,EXIT-EVIDENCE-2,SELF-REVIEW,SELF-REVIEW-2,FINAL-FULLSIZE,REVIEW-FULLSIZE-2,CHECKPOINT-FULLSIZE}.md/html`, `round2-final/`, `base-75e12581/`, native PNGs, `round2-focused.log`, `verify_base_lines.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| One lead owns each front, with at most four numbered cast lines | `final-loop/*.json` page-1 text + native crops `final-*-a4-cover-100.png`, `final-*-phone-cover-100.png` | 5 days × 2 frames shot; 8/10 route rows fire; no `01–06` wall, no Local event lead | `heavy-14` route reporter is empty; its cover still composes with `layout.cover_admissible=video-lead` |
| No reason prose, desk index or item count reaches a front | `loop-state.json` `dev_words` + `FINAL-FULLSIZE.html`; `test_curated_front.py`, re-pinned cover tests | cover frames clean; day-28's remaining `dev_words` FAIL is page 3 (News body, pre-existing at base) | Page-3 credit `k__` is ingest data, not owned here |
| Day-28 false picture sentence is gone; its best picture is bound to its own headline | `probe_design_facts.py` -> `design-facts.json` (2 pictures 2200×1452/2198×1219, `can_dominate=True`); `final-day-2026-11-28-a4-cover-100.png` | sentence absent; Xiaomi still (271 px of 646) sits with its headline | No dominant picture leads a front in these five days; picture-lead family checked at checkpoint/reference only |
| Contents prints true pages, also-today and ledger weights | `test_curated_front.py::test_contents_never_prints_page_zero`, `::test_contents_carries_also_today_and_the_day_weights`; `final-day-2026-11-29-a4-contents-100.png` | 6 falsifiers pass; `0` gone; four cast lines and bars from ledger | Weight bars are drawn as rule widths, not a separate critic rule |
| Focused gates are green on the rebased revision | `round2-focused.log`, ruff, ruff format --check, pyrefly, lint-imports, check_sizes | 125 passed, 2 skipped, 2 deselected; static checks 0 errors, sizes 0 problems | Two slow tests fail at base 4df1a05b (logs `base-slow-*.log`); full gate reserved for manager |
| Rebase uses landed helpers; no second handle/source copy | `EVIDENCE-2.md` page-text scan over `round2-final/*.json` | `ShinMegamiBoson` 0, `k__` 0; day-28 Aoashi now Watching, not News | Aoashi still leads day-29; editor selection is outside this lane |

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
- Pre-existing, outside this lane: `heavy-2026-11-14` emits `art.route=None` although a page plan composes and shoots; loop route row FAIL.
- Pre-existing at base: `k__` in day-28 News body (page 3) and two slow/failing tests `test_the_fold_leaves_every_multi_desk_front_byte_identical`, `test_masthead_footer_and_index_share_one_minute_owner` (base logs in evidence/cover).

## Terminal Status
- **Current state:** EVIDENCE-2 exit delivered; branch rebased and committed, READY_FOR_REVIEW with focused gates.
- **Next action:** manager rules on the Aoashi lead and day-30 exhibit picture defect, merges with ADR-0088 amendment 27, runs the full gate.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
# Lane: focused tests of touched modules and their direct callers only.
# The manager runs the full gate once on the final merged revision.
```
