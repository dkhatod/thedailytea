# repo-context-layers — work log

**Wall clock:** 2026-12-17T03:52:35-05:00 → 2026-12-17T04:08:50-05:00 (16.3 min)   **Commands:** 26   **Guarded seconds:** 83.1 s (verify-changed) + 119.1 s sabotage wall + seam gate
**Tip at start:** 90565a148   **Tip at end:** (see report)   **Files touched:** 18

## LOG

```jsonl
{"t": "2026-12-17T03:52:35-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T03:53:00-05:00", "stamp": "derived", "cmd": "git coworktree add -b lane/repo-context-layers /tmp/wt-rcl origin/land/final5", "exit": 0, "why": "worktree at 90565a148"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 1, "why": "red-first: 3 failed (index and eight CONTEXT.md missing) before any doc was written"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'test(context): red-first gate...'", "exit": 0, "why": "commit 3c62a59f7, the red test in history"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 0, "why": "3 passed after the eight CONTEXT.md files + docs/agent-context/README.md"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py", "exit": 0, "why": "citations green after replacing the example path.py::symbol prose in docs/CONTEXT.md"}
{"t": null, "stamp": "none", "cmd": "git rm docs/composer-design.md docs/layout-and-rendering.md docs/paper-page-design.md", "exit": 0, "why": "delete the three Expired tombstones after checking queue branches"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census consumers moved (explain 84->86, selftest 82->84) -> projection section 6 re-quoted"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after the quote update"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=90565a148", "exit": 0, "why": "1 changed file, 0 over budget/ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=90565a148", "exit": 0, "why": "0 introduced after pyrefly narrowing fix"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 90565a148", "exit": 0, "why": "seam gate executed 3 checks for composition + schema"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=90565a148", "exit": 0, "why": "47 passed, 1 skipped, 83.5 s, peak 498 MB, 3 selected test files"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "work-log tip-audit mention moved records 33->34 (total 75->76); §6 re-quoted 86+84+76+44=290"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "1 of 4 walls stale at 61246f021: sabotage re-read 47/47 BITE, 119.1 s; tip_stamps.json committed"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 pass at 60889d408 clean; 1 red = suite green at this tree (lander's land-suite receipt, expected in a lane)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "30 pre-existing red tracked logs at the base; repo-context-layers.md is not among them (0 matches)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=90565a148", "exit": 0, "why": "final clean commit: 47 passed, 1 skipped, 83.1 s (static 8.1 s + tests 73.5 s), peak 121 MB"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=90565a148; make verify-static-delta BASE=90565a148", "exit": 0, "why": "1 changed file 0 over; static delta PASS 0 introduced"}
```

## 1. Where I started, and why there

Read `docs/harness/HEAD.md`, `HOWTO-*`, `WORKLOG.md`, the scout study (sections A, (c), (d)),
`docs/agent-context/TEMPLATE.md`, the root and directory `AGENTS.md`, `harness/harness.toml`,
`pyproject.toml` import-linter contracts and the layers' code. The brief's premise held except one
path: `records/studies/` is not a tracked directory here; the shared study tree is
`harness-local/agent-workflow/records/studies/`, so the study was written there (gitignored).

## 2. The recon that paid, and the recon that did not

- Paid: `grep -rln '^governs:' docs/` named the twelve pages that carry `governs:`/`verified:`,
  which decided which governing doc each CONTEXT.md points at; `git branch -r | grep -c '^  origin/lane/'`
  measured 23 active lane branches (not 54 — 486 non-ancestor refs overall), and a `git diff
  origin/land/final5...<branch>` sweep showed none touches or cites the three tombstones.
- Paid: `docs/projection-layer-design.md` §6 is pinned to `evidence/projection/census.json`
  consumer counts; deleting docs and adding context docs moved them (explain 84->86, selftest
  82->84, sum 285->289), found by the pin's own test after `rederive.py`.
- Did not pay: reading `docs/harness/CONTEXT-PLAN.md` (21 KB, a separate token-spend plan, not the
  layer convention); re-reading the full ADR-0088 series instead of `docs/composition-engine.md`'s
  ownership section + the import-linter block.

## 3. Decisions, and what decided them

- **Eight layers, not nine:** curated, composition, core, services, repositories, scripts, harness,
  docs. `evidence/` is receipts, never a gate; named in the index's deferred list rather than given
  a file now. Reversal: adding one row + file, trivial.
- **Template shape owned by the template:** the test reads `docs/agent-context/TEMPLATE.md` for the
  H1, metadata keys and H2 order instead of hard-coding headings, so the template stays the owner.
- **Paths repo-relative in backticks:** the test resolves every backticked token with a `/` against
  the repo root and checks `::symbol` with `check_doc_citations._defines`, so a `CONTEXT.md` cannot
  silently name a moved file. Reversal: the convention is one line in the index.
- **Delete the three tombstones:** owner rule says stale docs default delete and git is the archive;
  queue check was clean; `check_doc_headings` counts whole-file deletions as decisions (exit 0).
- **No `make where` and no renames:** both deferred until the land queue drains, per scout (c).

## 4. Dead ends, with their price

- Writing the provenance example `path.py::symbol` in `docs/CONTEXT.md` made
  `check_doc_citations` red (`docs/CONTEXT.md:8 path.py::symbol — missing file`), ~10 s; fixed by
  saying "file plus symbol with `::`". Lesson: any `.py::name` string in `docs/` is a citation.
- The test's first version returned the row list with a `.group` after `assert all(row)`; pyrefly
  reported 1 introduced `missing-attribute` (found by `verify-static-delta`, one edit).
- First deletion check over all 486 refs showed 85 "HIT" rows, all the same old tombstone commit
  `24694bc79` (8 Dec) not in `final5`; restricting to active `origin/lane/*` and the three-dot diff
  showed zero active branch touches. ~2 min, not wasted: it proved the deletes safe.

## 5. What I could not find

- The brief said `records/studies/...`; no tracked `records/` exists in this repo. The only
  `records/studies/` lives under the gitignored `harness-local/agent-workflow/` and is per-worktree
  (a coworktree copy, different inode), so the study was written to the shared main clone's copy and
  the worktree's copy. A tool that prints the shared study path would have stopped the check.
- No active queue manifest listing "54 unlanded branches": `origin/lane/*` had 23 refs. If a
  queue list exists somewhere in `harness-local/`, I did not find it.

## 6. Where I waited

- `make verify-changed BASE=90565a148`: 83.5 s (static 6.8 s + 3 selected tests 75.2 s, 47 passed,
  1 skipped, peak 498 MB). `uv run lint-imports` inside the seam gate ran as part of the seam checks.
- No other wait ≥ 30 s.

## 7. What I would delete, and what I would keep

- Deleted: the three three-line "Expired." tombstones (`docs/composer-design.md`,
  `docs/layout-and-rendering.md`, `docs/paper-page-design.md`).
- Kept: `docs/agent-context/TEMPLATE.md` — it is now the single owner of the context-file shape the
  test reads.

## 8. What I would tell the next lane, in three lines

1. Do not add a backticked path shorthand like `core/highlights.py` or `styles/magazine/` to a
   `CONTEXT.md`; the test resolves every `/` token from the repo root.
2. Adding any `.md` under `docs/` or this work log can move the projection census consumer counts
   (§6 of `docs/projection-layer-design.md`); run `uv run python scripts/rederive.py` and re-quote,
   then run `make tip-audit ARGS=--require-tip` at the clean tip (the lander's suite receipt is the
   expected red in a lane).
3. A new `CONTEXT.md` inside `backend/app/composition/` or `backend/app/repositories/` triggers the
   seam gate's checks (composition pipeline, lint-imports, repository scoping test) — expected, not
   a red.

## 9. Honest numbers

- Test gate: 149 lines, 3 tests, 0.97 s warm — **evidenced** (pytest output).
- `verify-changed`: 83.1 s, 47 passed / 1 skipped, peak 121 MB at the final commit — **evidenced**
  (receipt `20261217T090734-7855c4ad71`; first run 83.5 s / 498 MB cold).
- Work time 16.3 min to final checks (03:52:35 -> 04:08:50) — **evidenced** (clock readings).
- Wall stamps: sabotage re-read at 61246f021, 47/47 BITE in 119.1 s — **evidenced**
  (`scripts/tip_stamps.json`, rederive output).
- "Eight context files answer the owner ask" — **unevidenced** until a reader tries the path; the
  mechanical half (headings/paths/index) is evidenced by the test.
- Brief premise "54 unlanded branches" vs 23 active `origin/lane/*` — **evidenced** by branch
  listing; the queue list was not found (**unevidenced** whether 54 counts something else).

## 10. Tools I did not use, and why

- `make find` — not_used: `git grep` and `grep -rln '^governs:'` were narrower for a docs/tree survey.
- `make explain` — not_used: the contract and map pages (`docs/harness/MAP.md`, `HOWTO-tooling.md`)
  already answered what each verb is; no gate-vocabulary lookup was needed.
- `make cost` — not_used: the selected 3-test run was known small; `verify-changed` printed peak
  498 MB under a 4000 MB cap.
- `make verdict` — not_used: this lane changes docs (all `.md` changes are docs/config-only per
  `land-check`), no code-owner adjudication was asked.
- `make lanes` — not_used: the lane wrote only new `CONTEXT.md`/`README.md`/test files and the three
  tombstone deletes, none claimed by another lane's diff (checked with `git diff ...`).
