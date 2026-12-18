# projection-doc-derived-pass2 — work log

**Wall clock:** 2026-12-16T17:03:45-05:00 → (open)   **Commands:** 15   **Guarded seconds:** unknown
**Tip at start:** 302b263b5   **Tip at end:** dd0e9f368 (checked tree; this log + pins commit follows)   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-16T17:03:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~16:50", "stamp": "derived", "cmd": "git coworktree add -b lane/projection-doc-derived-pass2 /tmp/wt-pdd2 lane/projection-doc-derived  # 302b263b5, not merged into origin/land/final5 9b6d5adb5", "exit": 0, "why": "continuation off the lane tip (review sha 302b263b5)"}
{"t": "~16:52", "stamp": "derived", "cmd": "make brief-check BRIEF=harness-local/agent-workflow/briefs/projection-doc-derived-pass2.md", "exit": 2, "why": "no premise table: a continuation brief"}
{"t": "~16:54", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline -q  # throwaway detached worktree /tmp/wt-pdd2-before at 302b263b5 with a simulated current suite receipt", "exit": 1, "why": "RED before fix: assert '66/66' in page printing '70/70'"}
{"t": "~16:55", "stamp": "derived", "cmd": "uv run python scripts/view.py walls  # clean detached worktree at base 9b6d5adb5", "exit": 0, "why": "base reads 66/66, 0 red: the +4 is the lane's, not a floor move"}
{"t": "~17:04", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_rederive.py harness/tests/test_visibility_impact.py -q", "exit": 0, "why": "65 passed"}
{"t": "~17:05", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_check_doc_headings.py -q", "exit": 0, "why": "17 passed"}
{"t": "17:10:31-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py  # clean at 295705573", "exit": 0, "why": "census/report unchanged, 0 of 4 walls to re-read after the 47/47 sabotage re-read at d72d1cfbb"}
{"t": "17:11:09-05:00", "stamp": "observed", "cmd": "make check-sizes-changed BASE=9b6d5adb5", "exit": 0, "why": "8 changed file(s), 0 over budget, 1 over ceiling (census.py 929/929 recorded debt)"}
{"t": "17:11:16-05:00", "stamp": "observed", "cmd": "make verify-static-delta BASE=9b6d5adb5", "exit": 1, "why": "1 introduced: scripts/tests/test_view.py E501 on the docstring edit; fixed, then PASS"}
{"t": "17:12:25-05:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_rederive.py harness/tests/test_visibility_impact.py -q", "exit": 0, "why": "108 passed, 1 skipped (baseline test skips in a lane tree: suite receipt stale)"}
{"t": "17:14:13-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=9b6d5adb5  # stopped at 300 s", "exit": 124, "why": "routed to the whole suite: evidence/projection/census.py is a changed python file no static importer reaches (it runs as a subprocess); HEAD forbids waking the wide gate in a lane"}
{"t": "~17:19", "stamp": "derived", "cmd": "detached worktree at dd0e9f368 + simulated current suite receipt -> uv run python scripts/view.py walls; uv run pytest scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline -q", "exit": 0, "why": "70/70, 0 red, 0 stale, 413 B; baseline test 1 passed"}
{"t": "17:20:33-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=9b6d5adb5", "exit": 0, "why": "green for 8 file(s) (the static stage verify-changed could not reach)"}
{"t": "17:20:44-05:00", "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 at the lane tip; sole red is suite receipt stale (5624084ece9d vs dd0e9f368); 0 of 4 walls stale"}
{"t": "17:21:20-05:00", "stamp": "observed", "cmd": "make verify-docs BASE=9b6d5adb5", "exit": 2, "why": "seam check clean; scrub named 5 home paths: 4 pre-existing + this log's BRIEF path (fixed to relative)"}
```

## 1. Where I started, and why there

The review JSON first (`reviews/projection-doc-derived.json`): one blocker, `census.py`
`RECORDED_BASELINES["tip-audit checks"]` and `census.json` recorded 66 while the lane tip runs 70
logs (47 sabotage-catalogue anchors + 23 others), so on a clean landing tree
`scripts/tests/test_view.py::test_walls_clean_page_equals_the_recorded_baseline` asserts 66/66
against a 70/70 page. Followups: §2 wording ("one check per proof" is wrong), three worklog count
sentences, and `check_doc_headings --base 9b6d5adb5` red on the rewritten `STATE.md` heading.
`lane/projection-doc-derived` (`302b263b5`) is not merged into `origin/land/final5` (`9b6d5adb5`),
so the pass2 worktree branches off the lane tip.

## 2. The recon that paid, and the recon that did not

- **Paid:** reproducing the red before touching the baseline. A detached worktree at `302b263b5`
  with a simulated current suite receipt (digest over `git ls-files -s` minus the receipt line — the
  same shape `land_check.suite_green` checks) made `view.py walls` print
  `70/70 … 0 red … tree clean` in 5 s, and `test_view.py` failed with exactly
  `assert 'tip-audit: 66/66 check(s) pass' in 'tip-audit: 70/70 …'` (exit 1). No 559 s `land-suite`
  was needed to see the blocker.
- **Paid:** a clean detached worktree at base `9b6d5adb5` prints `66/66` (0 red), confirming the
  review's arithmetic: 66 → 70 is the lane's own four new sabotage catalogue rows, not a
  landing-floor-v2 move.
- **Paid:** counting `tip_audit.Audit.findings` by kind: 47 anchor + 18 census + 2 agree + 1 shared
  + 1 pin + 1 suite = 70. That is what the §2 cell now says instead of "one check per proof".
- **Paid:** reading `scripts/doc_heading_allows.toml` before reaching for an "exclude": it is
  tracked decisions, and `scripts/check_doc_headings.py` has no exclude hook. `--base 9b6d5adb5`
  also names two existing unmatched rows (ADR-0095, REVIEW.md) as non-fatal, so an allow row for
  `STATE.md`'s lost base heading is the in-scope fix.
- **Did not pay:** `make brief-check` on this continuation brief: exit 2, no premise table (~1 s).
- **Did not pay:** reading `check_doc_headings.py` end-to-end looking for an exclusion list; there
  is none, and the allow-row header says why. ~1 min.

## 3. Decisions, and what decided them

1. **Bump the one owner, re-derive the JSON.** 66 → 70 in
   `evidence/projection/census.py::RECORDED_BASELINES` (same width, so the 413 B `walls` page does
   not move), then `scripts/rederive.py` rewrote the one line in `census.json`. The test's docstring
   stopped hardcoding "66 checks" (a second home of the number) and now names the pinned baseline.
2. **§2 wording names the checks, not a fictional per-proof count.** One check per
   sabotage-catalogue anchor plus the census-witness, proof-coverage, agree, shared, pin and suite
   checks; the recorded count stays in `byte_baselines["tip-audit checks"]`. No census number is
   quoted in the page, so `HAND_COPIES` stays clean.
3. **Three worklog sentences corrected in `projection-doc-derived.md`** (plus the suite-check
   sentence in the same bullet, which wrongly said the floor tip was 69/70): the receipt matches the
   base tree by digest even though its `sha` field names `5624084ece9d`, so base reads 66/66 and the
   lane's +4 catalogue rows make 70; `HAND_COPIES` has 18 shapes, not six; the base's §3/§6 had 18
   hand-copy shapes, not 14.
4. **`STATE.md` heading red fixed by one allow row, not a gate change.** The lane working-state file
   is rewritten per `docs/harness/HEAD.md`; its base H1 is the previous lane's status, not a
   navigation section. Recorded in `scripts/doc_heading_allows.toml` with the reason; the row is
   unmatched (named, non-fatal) against bases that do not carry that heading.
5. **Design followups skipped as the brief says** (declared-edge validation, undeclared data
   DOC_ONLY, shape-based guard): recorded in the review only.
6. **`verify-changed` cannot scope this tree.** Bumping `RECORDED_BASELINES` in
   `evidence/projection/census.py` makes that file a changed python file, and the import graph sees
   no importer of it (its guard runs it as a subprocess). `impact.select` puts it in `blind` and
   `verify-changed` falls back to the whole suite (`--plan` exits 1 with "no importer: nothing
   static reaches evidence/projection/census.py"); the run was stopped at 300 s because
   `docs/harness/HEAD.md` forbids starting the wide gate in a lane. Its static stage was run
   directly (`make verify-static-changed BASE=9b6d5adb5`, green, 8 files) and the owning tests were
   run directly (108 passed, 1 skipped).

## 4. Dead ends, with their price

- Looking for an exclude hook in `check_doc_headings.py`: none exists; ~1 min. The owner's tracked
  allow row is cheaper and is the documented decision trail.
- The prior lane's worklog claim that `tip-audit`'s suite check is red at the floor tip too: it
  compares the receipt digest (receipt line excluded), and the base merge tree matches the receipt
  tree, so base reads 66/66. Correcting it cost one sentence.

## 5. What I could not find

- A way to make `make tip-audit ARGS=--require-tip` read 70/70 at a lane tip without running
  `make land-suite` (559 s): the `suite` check compares the tree digest, and any lane edit moves
  it. The clean-landing state is verified in a throwaway worktree with a simulated current receipt
  (the review's own method); the real receipt stays the lander's to sign.
- No exclusion mechanism for working files in the heading sweep — the owner's file is allow rows
  only, so each lane that rewrites `STATE.md` against a base carrying the prior lane's heading owes
  a row (or the owner adds an exclude).

## 6. Where I waited

- `pytest scripts/tests/test_projection_census.py scripts/tests/test_view.py -q`: 99.56 s (the view
  tests run real pages/walls). Everything else ran in under 10 s; the simulated receipt worktree
  built its venv in 0.2 s.

## 7. What I would delete, and what I would keep

- **Delete:** the hardcoded `66 checks` in the `test_view.py` docstring (a second home of the
  recorded baseline) — done; the test already reads the recorded value.
- **Keep:** the single recorded baseline in `census.json` + the `tip-audit checks` key; the doc now
  names the check mix without quoting a count, and the clean-landing simulation is a 5 s way to
  check a landing tree without a 559 s suite.

## 8. What I would tell the next lane, in three lines

1. Add or remove a sabotage catalogue row and bump `RECORDED_BASELINES["tip-audit checks"]` in the
   same change — that baseline is the one owner of the count.
2. A clean base can read 66/66 while a lane tip reads 69/70: the suite check is a tree-digest
   compare, and only `make land-suite` re-signs the receipt.
3. Editing `evidence/projection/census.py` makes `verify-changed` fall back to the whole suite (no
   static importer reaches it: run `verify-static-changed` and the owning tests directly); rewriting
   `STATE.md`'s H1 needs one `scripts/doc_heading_allows.toml` row (no exclude hook exists).

## 9. Honest numbers

- Cost avoided by simulating the receipt instead of running `make land-suite`: the base receipt
  records 559.0 s; the simulation + view read took ~5 s → **~554 s saved, evidenced** (base
  `evidence/suite_green.json` seconds field and the 5.11 s failing test).
- Before-fix red reproduced on the same input: **evidenced** (pytest exit 1, 5.11 s, 66/66 vs
  70/70).
- Lane wall clock for the fix: **unevidenced** (estimated ~15 min while writing this).
- `make verify-changed` fallback cost: stopped after 300 s; **evidenced** by the "no importer" plan
  line and the 300 s timeout.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the review and brief named every file; `grep`/`read` was enough.
- `make explain` — `not_used`: no gate contract change; `docs/harness/HEAD.md` and the script
  docstrings answered.
- `make cost` — `not_used`: the suite cost was already in the receipt's `seconds` field.
- `make verdict` — `not_run`: the lander's receipt signs the suite; lane gates are `verify-changed`
  and `tip-audit`.
- `make lanes` — `not_used`: no other lane was editing these files in this worktree.
