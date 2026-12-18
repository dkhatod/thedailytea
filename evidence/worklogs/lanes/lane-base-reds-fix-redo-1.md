# base-reds-fix-redo-1 — work log

Lane `lane/base-reds-fix-redo-1`, worktree `/tmp/wt-brfr1`, floor `origin/land/final5` @
`08386e4eb` (fetched 2026-12-18; unchanged from the brief). Brief:
`harness-local/agent-workflow/briefs/base-reds-fix-redo-1.md`. OptMem skipped.

## LOG
```jsonl
{"t": "10:51", "stamp": "observed", "cmd": "git coworktree add -b lane/base-reds-fix-redo-1 /tmp/wt-brfr1 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin --quiet && git rev-parse origin/land/final5", "exit": 0, "why": "floor"}
{"t": null, "stamp": "none", "cmd": "git show 3de1e22e5 --stat && git show --format= 3de1e22e5 -- docs/data-model.md docs/art-direction.md docs/extension-seams.md", "exit": 0, "why": "reference"}
{"t": null, "stamp": "none", "cmd": "git branch -a | grep -i docs-truth; for b in origin/lane/docs-truth-pass3 lane/docs-truth-pass3; do ... done; grep -n 'quotes_no_census\\|consumer_counts' scripts/tests/test_projection_census.py", "exit": 0, "why": "blocker1"}
{"t": null, "stamp": "none", "cmd": "grep -n server_default backend/migrations/versions/20261213_1700_0042_curated_default.py && git grep -n composer -- docs/schema.md && sed -n '88,110p' backend/app/repositories/profiles.py", "exit": 0, "why": "reread"}
{"t": null, "stamp": "none", "cmd": "git grep -n -E '(edition|rhythm)\\.(folio_mismatch|item_twice|reading_page_foreign|picture_missing|dead_page|glyph_overlap|word_cut|density_alternates)' -- backend/app && git grep -n word_wider_than_measure -- backend/app && git grep -n 'summarize\\|Summarizer' -- backend/app", "exit": 0, "why": "reread"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python /tmp/falsifier-brfr1.py", "exit": 1, "why": "red-before"}
{"t": null, "stamp": "none", "cmd": "edit docs/data-model.md docs/extension-seams.md docs/art-direction.md", "exit": 0, "why": "truth-fix"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python /tmp/falsifier-brfr1.py", "exit": 0, "why": "green-after"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_check_doc_citations.py scripts/tests/test_projection_census.py scripts/tests/test_concepts.py -q", "exit": 0, "why": "owning-tests"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/check_doc_freshness.py && .venv/bin/python scripts/check_doc_citations.py && .venv/bin/python scripts/check_doc_headings.py", "exit": 0, "why": "doc-gates"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "static-delta"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "seam"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/check_sizes.py --changed 08386e4eb && .venv/bin/python scripts/check_sizes.py", "exit": 0, "why": "sizes"}
{"t": "10:52", "stamp": "observed", "cmd": "git add docs/data-model.md docs/extension-seams.md docs/art-direction.md && git commit -F /tmp/commitmsg1.txt", "exit": 0, "why": "commit"}
{"t": "10:52", "stamp": "observed", "cmd": "git commit --amend -F /tmp/msgfix.txt", "exit": 0, "why": "message"}
{"t": "10:52", "stamp": "observed", "cmd": ".venv/bin/python scripts/verify_changed.py --base 08386e4eb", "exit": 0, "why": "verify-changed"}
{"t": "10:53", "stamp": "observed", "cmd": "git add evidence/worklogs/lanes/lane-base-reds-fix-redo-1.md STATE.md && git commit -m 'docs(lane): worklog and STATE for base-reds-fix-redo-1'", "exit": 0, "why": "commit"}
{"t": "11:00", "stamp": "observed", "cmd": ".venv/bin/python scripts/rederive.py", "exit": 0, "why": "rederive"}
{"t": "11:05", "stamp": "observed", "cmd": "git add scripts/tip_stamps.json && git commit -m 'chore(walls): re-read sabotage at 63ade3bcb for the extension-seams doc edit (64/64 guards bit, 289.2 s)'", "exit": 0, "why": "commit"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python -m pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_check_doc_citations.py scripts/tests/test_projection_census.py scripts/tests/test_concepts.py -q", "exit": 0, "why": "owning-tests"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python scripts/verify_changed.py --base 08386e4eb", "exit": 0, "why": "verify-changed"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python scripts/static_delta.py --base 08386e4eb", "exit": 0, "why": "static-delta"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python harness/bin/harness.py check --fail-on-seam --base 08386e4eb", "exit": 0, "why": "seam"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python scripts/check_sizes.py --changed 08386e4eb && .venv/bin/python scripts/check_sizes.py", "exit": 0, "why": "sizes"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python scripts/tip_audit.py --require-tip", "exit": 1, "why": "tip-audit"}
{"t": "11:05", "stamp": "observed", "cmd": ".venv/bin/python harness/devx/worklog_lint.py", "exit": 1, "why": "log-lint"}
{"t": "11:07", "stamp": "observed", "cmd": "git add evidence/worklogs/lanes/lane-base-reds-fix-redo-1.md STATE.md && git commit -m 'docs(lane): final worklog and STATE for base-reds-fix-redo-1 (66 passed, falsifier red->green, sabotage wall re-read)'", "exit": 0, "why": "commit"}
{"t": "11:07", "stamp": "observed", "cmd": ".venv/bin/python scripts/rederive.py", "exit": 0, "why": "rederive"}
{"t": "11:16", "stamp": "observed", "cmd": "git add docs/projection-layer-design.md evidence/projection/census.json && git commit -m 'docs(derived): rederive census for the base-reds-fix-redo-1 worklog (tip-audit records 121 -> 122, total 174 -> 175)'; .venv/bin/python scripts/rederive.py", "exit": 0, "why": "commit"}
{"t": "11:23", "stamp": "observed", "cmd": "git add scripts/tip_stamps.json && git commit -m 'chore(walls): re-read sabotage at 2b47e9c1e after the rederived census commit (64/64 guards bit, 377.6 s)'", "exit": 0, "why": "commit"}
{"t": "11:23", "stamp": "observed", "cmd": ".venv/bin/python -m pytest scripts/tests/test_check_doc_freshness.py scripts/tests/test_check_doc_citations.py scripts/tests/test_projection_census.py scripts/tests/test_concepts.py -q", "exit": 0, "why": "owning-tests"}
{"t": "11:26", "stamp": "observed", "cmd": ".venv/bin/python scripts/verify_changed.py --base 08386e4eb", "exit": 0, "why": "verify-changed"}
{"t": "11:23", "stamp": "observed", "cmd": ".venv/bin/python scripts/static_delta.py --base 08386e4eb && .venv/bin/python harness/bin/harness.py check --fail-on-seam --base 08386e4eb && .venv/bin/python scripts/check_sizes.py --changed 08386e4eb && .venv/bin/python scripts/check_sizes.py", "exit": 0, "why": "gates"}
{"t": "11:23", "stamp": "observed", "cmd": ".venv/bin/python scripts/tip_audit.py --require-tip", "exit": 1, "why": "tip-audit"}
{"t": "11:23", "stamp": "observed", "cmd": ".venv/bin/python harness/devx/worklog_lint.py", "exit": 1, "why": "log-lint"}
{"t": "11:23", "stamp": "observed", "cmd": ".venv/bin/python scripts/rederive.py", "exit": 0, "why": "rederive"}
```

## 1. Where I started, and why there

Brief `base-reds-fix-redo-1`: port only `3de1e22e5`'s three doc truth fixes from the stale
`base-reds-fix-pass2` stack onto floor `08386e4eb`. Started at the three pages and their governed
paths; did not cherry-pick the old stack.

## 2. The recon that paid, and the recon that did not

Paid: reading `3de1e22e5`'s diff for the three files (it gave the intended wording, then I
re-verified every statement on the floor). Checking whether `lane/docs-truth-pass3` was an
ancestor of `08386e4eb` showed blocker-1's root fix is NOT on the floor (unmerged at
`9436a19a0`), so it is only noted, not duplicated. Checking the floor's own governed paths
(migration 0042, `docs/schema.md:334`, `ProfileRepository.create`, `backend/app` symbol greps)
confirmed all three fixes still apply; the old stack's `blurb and teaser modules were retired with
the legacy composer` was narrowed to `not on this tree` because the legacy composition pipeline
still exists for legacy editions.

Did not pay: nothing; no wide search was needed beyond targeted `git grep`.

## 3. Decisions, and what decided them

- Kept the constraint truth: the SQL CHECK permits `legacy`, `intent` and `curated`; only the
  default and `ProfileRepository.create` are `curated`.
- Summarizer row and §2.8: name only; no `Summarizer` symbol and no `summarize(` call in
  `backend/app`, no blurb/teaser module on this tree.
- art-direction: only `edition.folio_mismatch` (`flow/folios.py:101`) exists; the six other
  `edition.*` codes and `rhythm.density_alternates` are proposed; `flow/invariants.py` is not
  built; the word cut is `fit.word_wider_than_measure` (`typeset/lines.py:31`).
- `verified:` bumped 2026-12-17/2026-12-16 -> 2026-12-18 only after re-reading each page against
  its governed paths.

## 4. Dead ends, with their price

- The first `rederive.py` run was killed by the tool timeout at 120 s while its child `make
  sabotage` was re-reading the sabotage wall (the docs/extension-seams.md edit moves that wall's
  input digest). The child finished at 10:59:24 and restored the tree (0 paths changed); the rerun
  at 11:00 completed and recorded the wall (64/64 guards bit, 289.2 s).
- Committing the rederived census moved the same wall again (evidence/projection/census.json is
  also a sabotage wall input), so rederive re-read sabotage at 2b47e9c1e (377.6 s under machine
  contention). Price of the ordering: one redundant sabotage read (~4.8 min at the first timeout,
  then 289.2 s + 377.6 s of recorded reads).

## 5. What I could not find

`docs-truth-pass3` (`9436a19a0`) is not an ancestor of `08386e4eb`; blocker-1's projection root
fix is still unlanded (land-76 carries it).

## 6. The one deletion I believe in

None; this lane only rewrites three false claims.

## 7. Three lines for the next lane

- Blocker-2 falsifier: `/tmp/falsifier-brfr1.py`; RED exit 1 on the floor, GREEN exit 0 after.
- `docs-truth-pass3`'s "projection page quotes no census number" root fix is not on the floor; a
  worklog file still moves census counts if it adds needles.
- Changing docs/extension-seams.md or evidence/projection/census.json moves the sabotage wall's
  input digest, so `rederive.py` re-reads `make sabotage` (289-378 s) and rewrites
  `scripts/tip_stamps.json`; run it with a generous timeout, and commit derived pins before the
  last wall read.

## 8. Estimates

- Owning doc tests: 36.25 s first run, 44.44 s at `b078470cc`, 38.83 s at the final tip
  (evidenced: pytest output, 66 passed each).
- verify-changed: 18.0 s first (docs only, 0 python files selected), 26.9 s at `b078470cc`, 125.0 s
  at the final tip (static 8.0 s + 45 tests 115.4 s; the census/doc change selected
  `test_projection_census.py` and `test_view.py`).
- Sabotage wall re-reads: 289.2 s at 11:00 and 377.6 s at 11:16 (evidenced: rederive output).

## 9. Checks at the final tree (436f1f3a1)

- Blocker-2 falsifier: RED on floor `08386e4eb` (exit 1, AssertionError), GREEN after (exit 0,
  `claim_present=False schema_curated=True`).
- Owning doc tests: `test_check_doc_freshness`, `test_check_doc_citations`,
  `test_projection_census`, `test_concepts` -> 66 passed in 38.83 s.
- `scripts/check_doc_freshness.py`, `check_doc_citations.py`, `check_doc_headings.py`: exit 0.
- `verify_changed.py --base 08386e4eb`: exit 0, 125.0 s, selected 2 of 902 test files
  (`scripts/tests/test_projection_census.py`, `scripts/tests/test_view.py`), 45 tests green.
- `static_delta.py --base 08386e4eb`: PASS (0 introduced, 0 pre-existing). `harness.py check
  --fail-on-seam`: exit 0 (no seam touches). `check_sizes.py --changed 08386e4eb`: vacuous green;
  whole tree: 2270 files, 1675 budgets, 0 over budget, 30 over ceiling (named debt), exit 0.
- `rederive.py` at `436f1f3a1`: exit 0, 0 of 4 wall(s) to re-read, "every pin matches this tree".
  The worklog commit rederived census tip-audit records 121 -> 122 (total 174 -> 175) into
  `docs/projection-layer-design.md` (commit `2b47e9c1e`); the sabotage wall was re-read at
  `2b47e9c1e` (64/64 guards bit) and recorded in `scripts/tip_stamps.json` (commit `436f1f3a1`).
- `tip_audit.py --require-tip` at `436f1f3a1`: 86/87, 1 red = lander's `evidence/suite_green.json`
  stale (read at `279863bc7d35`; lane never runs `land-suite`), 0 of 4 walls STALE, tree clean.
- `worklog_lint.py`: own log green after adding the `lane start` row; the one corpus red
  (`verify-changed-plugin-edges-1.md`, no §10) is pre-existing at `08386e4eb`.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the three pages and their governed paths; read them directly)
- `make explain` — not_used (no red gate to explain; owning doc tests named in the brief)
- `make cost` — not_used (docs-only prose edits; owning tests 36 s, no pool or budget cap to price)
- `make verdict` — not_run (no merge question; lane works in its own worktree)
- `make lanes` — not_used (lane owns its own worktree; no shared tracked file claimed)
