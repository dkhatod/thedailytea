# base-reds-fix-redo-1 — work log

Lane `lane/base-reds-fix-redo-1`, worktree `/tmp/wt-brfr1`, floor `origin/land/final5` @
`08386e4eb` (fetched 2026-12-18; unchanged from the brief). Brief:
`harness-local/agent-workflow/briefs/base-reds-fix-redo-1.md`. OptMem skipped.

## LOG
```jsonl
{"t": null, "stamp": "none", "cmd": "git fetch origin --quiet && git rev-parse origin/land/final5", "exit": 0, "why": "floor"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/base-reds-fix-redo-1 /tmp/wt-brfr1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "git show 3de1e22e5 --stat && git show --format= 3de1e22e5 -- docs/data-model.md docs/art-direction.md docs/extension-seams.md", "exit": 0, "why": "reference"}
{"t": null, "stamp": "none", "cmd": "git branch -a | grep -i docs-truth && git merge-base --is-ancestor lane/docs-truth-pass3 HEAD", "exit": 0, "why": "blocker1"}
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
```

## 1. Where I started, and why there

Brief `base-reds-fix-redo-1`: port only `3de1e22e5`'s three doc truth fixes from the stale
`base-reds-fix-pass2` stack onto floor `08386e4eb`. Started at the three pages and their governed
paths; did not cherry-pick the old stack.

## 2. The recon that paid, and the recon that did not

Paid: reading `3de1e22e5`'s diff for the three files (it gave the intended wording, then I
re-verified every statement on the floor). Checking `git merge-base --is-ancestor
lane/docs-truth-pass3 HEAD` showed blocker-1's root fix is NOT on the floor (unmerged at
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

None. The floor had not changed any surrounding text; all three hunks applied as truth edits.

## 5. What I could not find

`docs-truth-pass3` (`9436a19a0`) is not an ancestor of `08386e4eb`; blocker-1's projection root
fix is still unlanded (land-76 carries it).

## 6. The one deletion I believe in

None; this lane only removes three false claims.

## 7. Three lines for the next lane

- Blocker-2 falsifier: `life`-style script at `/tmp/falsifier-brfr1.py`; RED exit 1 on the floor,
  GREEN exit 0 after.
- `docs-truth-pass3`'s "projection page quotes no census number" root fix is not on the floor;
  adding a worklog still moves the census counts and rederive rewrites the doc quote.
- The legacy composition pipeline still exists for legacy editions; the Summarizer wording says
  "not on this tree", not "retired with the legacy composer".

## 8. Estimates

- Owning doc tests: 36.25 s (evidenced: pytest output, 66 passed).
- verify-changed (docs-only): 18.0 s (evidenced: verify-changed output).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the three pages and their governed paths; read them directly)
- `make explain` — not_used (no red gate to explain; owning doc tests named in the brief)
- `make cost` — not_used (docs-only prose edits; owning tests 36 s, no pool or budget cap to price)
- `make verdict` — not_run (no merge question; lane works in its own worktree)
- `make lanes` — not_used (lane owns its own worktree; no shared tracked file claimed)
