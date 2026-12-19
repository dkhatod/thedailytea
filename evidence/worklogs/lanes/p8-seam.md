# p8-seam — work log

**Wall clock:** 2026-12-16T10:02:00-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** b183acf5f   **Tip at end:** b183acf5f   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T10:02:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git cherry-pick 5655af5b8 670161744 onto origin/land/final5 @ 941748db6", "exit": 0, "why": "origin/land/final5 did not hold lane/p8-toy2; pass 3 needs the toy in the base"}
{"t": null, "stamp": "none", "cmd": "pytest harness/tests/test_p8_toy.py -q (new boundary test, old source)", "exit": 1, "why": "red-before: 2 failed (no core/home.py, selftest ModuleNotFoundError tdt_test_visibility)"}
{"t": null, "stamp": "none", "cmd": "pytest harness/tests/test_p8_toy.py harness/tests/test_product_facts.py harness/tests/test_selftest.py -q", "exit": 0, "why": "green-after: 57 passed"}
{"t": null, "stamp": "none", "cmd": "python scripts/rederive.py", "exit": 0, "why": "reachable live 288->289 for harness/core/home.py; census re-derived"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "60/60 after reachable pin and walls refresh"}
```

## 1. Where I started, and why there

The brief's base `origin/land/final5` was `941748db6`, and it did not yet contain `lane/p8-toy2`
(the branch was two commits ahead of merge-base `5cb7626ec`). I branched `lane/p8-seam` at
`941748db6` and cherry-picked the two toy2 commits (`5655af5b8`, `670161744`) so the pass-3 work had
`test_p8_toy.py`, `test_product_facts.py` and FRAMEWORK §11 to edit. `origin/land/final5` moved to
`5d0230556` during the run; the lane stays on the briefed base.

## 2. The recon that paid, and the recon that did not

`git grep HOME_ENV|run_root` named the four core importers and every tea caller; reading
`harness/bin/tdt_test_visibility/home.py` showed `run_root` calls `shared_checkout`, so the
dependency closure (not just two symbols) had to move for core not to import bin. `scripts/text.py`'s
docstring named the shadow trap (`harness/bin/harness.py` on `sys.path`), which the re-export
handles by putting the checkout root first. `scripts/concepts.py --check` was already stale on
`941748db6`; left alone.

## 3. Decisions, and what decided them

Moved the whole `home.py` (HOME_ENV, run_root, shared_checkout and its filesystem helpers) into
`harness/core/home.py`; `harness/bin/tdt_test_visibility/home.py` re-exports every name.
`selftest.py` now imports `HOME_ENV` from `harness.core.home` and drops its `sys.path` hack.
Reworded `HOME_ENV`'s comment to drop the `backend/` path so the ratchet never rises: core stayed
48, visibility fell 97->96 (total 147->146).

## 4. Dead ends, with their price

`docs/concepts.md` regeneration produced 16 unrelated rows because the briefed base was already
stale; reverted it and kept the ledger untouched (citation path re-exports `run_root`, so
`check_doc_citations` stays 0). First re-export docstring said "Tea-facing", adding one `Tea`
product fact back; reworded and the count fell as intended.

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines

Check whether `origin/land/final5` actually holds the branch you are stacking on before cherry-picking.
A moved symbol's dependency closure moves with it; re-export the old path.
Re-measure the fact count after wording any moved docstring; a synonym can silently re-add a fact.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
