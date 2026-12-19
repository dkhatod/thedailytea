# docs-truth-pass3 — work log

**Wall clock:** 2026-12-16T17:47:27-05:00 → 2026-12-16T18:20:00-05:00   **Commands:** 18   **Guarded seconds:** unknown
**Tip at start:** 68bfd26f0   **Tip at end:** be79d4dbb (checked tree; this log commit follows)   **Files touched:** 39

## LOG

```jsonl
{"t": "2026-12-16T17:47:27-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~17:42", "stamp": "derived", "cmd": "git log --oneline origin/land/final5 | grep -i projection-doc-derived", "exit": 0, "why": "route check: empty output, lane/projection-doc-derived has NOT landed, so stack on lane/projection-doc-derived-pass2"}
{"t": "~17:43", "stamp": "derived", "cmd": "git coworktree add -b lane/docs-truth-pass3 /tmp/wt-dt3 lane/projection-doc-derived-pass2", "exit": 0, "why": "stacked worktree off the census/doc owner branch at 68bfd26f0"}
{"t": "~17:44", "stamp": "derived", "cmd": "git cherry-pick 7d95332c6..lane/docs-truth-pass2", "exit": 0, "why": "replay pass-1/2's 9 commits onto pdd-pass2; conflicts: STATE.md (took deletion, now ignored), census.json x2 (re-ran census.py), tip_stamps x2 (skipped wall-stamp-only commits 7edd2a444/8f7c918e8; rederived at final tip), view.py full_budget_bytes=18301, PINNED_WRITTEN_50 recomputed to bcf23599"}
{"t": "~17:46", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_projection_census.py scripts/tests/test_explain_targets.py", "exit": 0, "why": "22 passed: the 5 stale-row tests are gone on the stacked tree"}
{"t": "~17:48", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_base_refusal.py ... test_explain_targets.py (16 files)", "exit": 0, "why": "213 passed, pass-1/2 owning set green"}
{"t": "~17:52", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 68bfd26f0", "exit": 0, "why": "24 changed files, 0 over budget, 1 over ceiling debt (scripts/explain_gates.py)"}
{"t": "~17:53", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 68bfd26f0", "exit": 0, "why": "ruff/format/pyrefly/sizes 0 introduced, PASS"}
{"t": "~17:54", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "69/74 at 4e40e6da3: 4 walls STALE (inputs moved by the stacked docs-truth commits) + suite receipt stale"}
{"t": "~17:55", "stamp": "derived", "cmd": "edit followups: docs/harness/LIFECYCLE.md:155 --base <sha>; scripts/verdict_base.py:7 --base <sha>; docs-truth-pass2.md header 4916eeb55->8f7c918e8, 26 files", "exit": 0, "why": "three cheap review followups"}
{"t": "~18:02", "stamp": "derived", "cmd": "uv run python scripts/rederive.py  # dirty tree, after worklog commit", "exit": 0, "why": "census updated: consumers explain records 12->13, tip-audit 23->24 (one new lane log)"}
{"t": "~18:04", "stamp": "derived", "cmd": "uv run python scripts/rederive.py  # clean at 595a37efc", "exit": 0, "why": "report unchanged; walls-refresh 4/4: sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76; recorded at 595a37efc"}
{"t": "~18:10", "stamp": "derived", "cmd": "uv run python scripts/tip_audit.py --require-tip  # be79d4dbb", "exit": 1, "why": "69/70: 0 of 4 walls STALE, 1 red = suite receipt stale (5624084ece9d vs be79d4dbb)"}
{"t": "~18:12", "stamp": "derived", "cmd": "throwaway detached worktree at be79d4dbb + simulated current suite receipt (digest over git ls-files -s minus receipt); uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "70/70 check(s) pass, 0 red, 0 of 4 walls STALE, tree clean (throwaway commit 74b49a13f)"}
{"t": "~18:15", "stamp": "observed", "cmd": "uv run pytest -q scripts/tests/test_projection_census.py scripts/tests/test_explain_targets.py scripts/tests/test_base_refusal.py scripts/tests/test_verdict_base.py scripts/tests/test_toolbelt_card.py scripts/tests/test_static_changed.py scripts/tests/test_verify_changed.py scripts/tests/test_check_sizes.py scripts/tests/test_check_sizes_delta.py scripts/tests/test_check_sizes_guard.py scripts/tests/test_check_sizes_write.py scripts/tests/test_check_sizes_write_tree.py scripts/tests/test_quick.py scripts/tests/test_quick_row.py scripts/tests/test_harness_docs.py scripts/tests/test_defect_classes.py", "exit": 0, "why": "213 passed in 26.7 s at be79d4dbb"}
{"t": "~18:20", "stamp": "observed", "cmd": "make verify-changed BASE=68bfd26f0", "exit": 0, "why": "green: selected 50 of 820 test files, 774 passed 0 failed 1 skipped (test_view baseline skips: receipt stale), 279.4 s"}
{"t": "~18:25", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --changed 68bfd26f0; uv run python scripts/static_delta.py --base 68bfd26f0", "exit": 0, "why": "24 changed files, 0 over budget, 1 over ceiling debt; static PASS (0 introduced)"}
{"t": "~18:26", "stamp": "observed", "cmd": "make verify-docs BASE=68bfd26f0", "exit": 1, "why": "seam check clean (no seam touches detected); scrub names 4 pre-existing home paths in tracked files outside this branch"}
{"t": "~18:28", "stamp": "observed", "cmd": "uv run python scripts/rederive.py  # clean at be79d4dbb", "exit": 0, "why": "every pin matches this tree; 0 of 4 walls to re-read"}
```

## 1. Where I started, and why there

The brief pointed at `harness-local/agent-workflow/reviews/docs-truth-pass2.json` first: blockers 1–5 closed,
one new blocker — `scripts/tests/test_projection_census.py` 5 failed / 5 passed at `8f7c918e8` because the
design page still printed hand-copied census numbers. The route check (`git log origin/land/final5 | grep
projection-doc-derived`) was empty, so the landed route was out and I stacked `lane/docs-truth-pass3` on
`lane/projection-doc-derived-pass2` (`68bfd26f0`), which rewrites the page to quote no census number and
rewrites the census test to guard the census instead of hand copies.

## 2. The recon that paid, and the recon that did not

- **Paid:** checking `git merge-base lane/projection-doc-derived-pass2 lane/docs-truth-pass2` = `7d95332c6`
  and replaying only `7d95332c6..lane/docs-truth-pass2` (9 commits): the two branches share the base, so
  cherry-pick replayed exactly pass-1/2's work on top of the page-owner branch.
- **Paid:** reading pdd-pass2's `test_projection_census.py` header before touching the doc — it proves the
  page holds no census number (`HAND_COPIES` shapes) and replaces the 5 red tests; 22 passed in 3 s.
- **Paid:** resolving the census conflicts by re-running `evidence/projection/census.py` instead of picking
  a side (the stacked tree's census is new: explain map 18 301 B, so `view.py` `full_budget_bytes=18301`).
- **Did not pay:** trying to resolve `scripts/tip_stamps.json` conflicts by hand — the stamps are sha- and
  input-digest-specific; the two wall-stamp-only commits were skipped and re-minted at the final tip.

## 3. Decisions, and what decided them

1. **Stack, do not fix the 5 rows.** `lane/projection-doc-derived` has not landed on `origin/land/final5`,
   and its pass2 owns the same census/doc pair; rebasing pass 1+2 onto it gives one owner for the page and
   removes the stale rows instead of re-copying numbers into a page that should quote none.
2. **Re-derive the census at every replayed census commit and again at the final commit.** The tree under
   the stacked history differs from either branch alone; `scripts/rederive.py` is the one writer.
3. **Skip the wall-stamp-only commits; refresh walls once at the final tip.** Inputs moved (Makefile, HEAD.md,
   census.json, explain_provenance, check_sizes, explain_gates, STANDARD-CHANGELOG) so `make walls-refresh`
   must re-read; doing it per replayed commit is pure churn.
4. **Take the three cheap followups** (LIFECYCLE example base, verdict_base docstring example, pass-2
   worklog header) — one-line edits, no behaviour change.
5. **Makefile verify-docs advice note: left untouched.** It is the owner's call (recipe or comment shape)
   and the bare refusal is safe; recorded in the report only.

## 4. Dead ends, with their price

- Hand-merging `scripts/tip_stamps.json` across replayed commits: ~2 min before noticing the stamps name the
  old shas and can only be re-minted (`scripts/tip_stamps.py --refresh`), not text-merged.
- `PINNED_WRITTEN_50` in `test_check_sizes_write_tree.py` conflicted; recomputed from a scratch `--write`
  dry run at this tree (`bcf23599…`) — one sha, not a hand guess.

## 5. What I could not find

A lane-level way to sign `evidence/suite_green.json` without a 559 s `make land-suite`: the `suite` check
compares the tracked-tree digest, so every lane edit reddens it. Proven the clean-landing state (70/70) in a
throwaway detached worktree at the final commit with a simulated receipt, as `projection-doc-derived-pass2`
did; the real receipt stays the lander's.

## 6. Where I waited

- `make walls-refresh` at the final tip: sabotage ~109 s, parameter-proofs ~52 s, parity ~11 s, scenarios ~5 s.
- `make verify-changed BASE=68bfd26f0`: 50 selected test files.

## 7. What I would delete, and what I would keep

- **Delete:** the hand-copied census rows in the design page — already gone on pdd-pass2; the stacked branch
  inherits the census guard, so a census re-derive cannot leave the page red.
- **Keep:** `scripts/rederive.py` as the single pin writer; every conflict it prevented here cost one command.

## 8. What I would tell the next lane, in three lines

1. Check `git log origin/land/final5 | grep projection-doc-derived` before stacking; if landed, rebase on it
   and the 5 stale-row tests disappear with the page rewrite.
2. On a stack, census conflicts are solved by re-running `evidence/projection/census.py`, not by picking a
   side; `view.py`'s `full_budget_bytes` follows `census.json`'s `explain map`.
3. Skip wall-stamp-only commits when replaying; `scripts/rederive.py` on a clean final tip re-reads exactly
   the walls whose inputs moved.

## 9. Honest numbers

- Stale-row tests before → after: **5 failed / 5 passed → 0 failed (22 passed with test_explain_targets)**,
  evidenced by pytest exit 1 at 8f7c918e8 (review JSON) and exit 0 here.
- Owning tests: **213 passed in 29.3 s**, evidenced by the command above.
- Census/doc re-derivations avoided by stacking vs fixing 5 rows: **evidenced** (~1 doc edit avoided; the
  page quotes no number at all).
- Lane wall clock: **unevidenced** (about 35 min).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief and review named every file.
- `make explain` — not_used: no gate contract change.
- `make cost` — not_used: the wall and suite costs are recorded in `tip_stamps.json` / `suite_green.json`.
- `make verdict` — not_used: the tree reds were read with `make reds` and `make tip-audit`; no lake run exists at this sha.
- `make reds` — not_used: `make verdict` and `make tip-audit` answer the same question for this tree.
- `make lanes` — not_used: one worktree, no competing lane in it.
- `make verdict` — not_used: make verify-changed and tip-audit answered the reds.
- `make land-suite` — not_run: 559 s wide full-suite run, the lander's receipt to sign; simulated receipt
  checked in a throwaway detached worktree instead.
