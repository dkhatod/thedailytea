# repo-context-layers-pass2 — work log

**Wall clock:** 2026-12-17T04:23:00-05:00 → 2026-12-17T04:40:00-05:00 (17 min)   **Commands:** 24   **Guarded seconds:** 96.7 s (verify-changed) + 134.1 s sabotage wall (re-read by rederive) + seam gate
**Tip at start:** 772f1ea12   **Tip at end:** 5ef80c15e + derived (see report)   **Files touched:** 11

## LOG

```jsonl
{"t": "2026-12-17T04:33:10-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/repo-context-layers-pass2 /tmp/wt-rcl2 origin/land/final5", "exit": 0, "why": "worktree at 772f1ea12; ~04:23, before lane-start was run"}
{"t": null, "stamp": "none", "cmd": "git merge --no-commit fd9ef3687", "exit": 0, "why": "7 lane commits; 4 derived conflicts (STATE, projection §6, census, tip_stamps) resolved by the lane's re-derived values"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_freshness.py", "exit": 0, "why": "12/56 top-level docs carry governs:+verified:; the sweep prints the unverified count at this tree (blocker 2 evidence; the count is not quoted here — it rots when a page is added)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 1, "why": "red-first after the gate edit: `tools.json` missing + `{kind, code, params}` copied from AGENTS.md; flow/ then caught once the slash test moved before the rstrip"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q", "exit": 0, "why": "4 passed after the three blockers and the shorthand fixes"}
{"t": null, "stamp": "none", "cmd": "mutation: backend/app/curated/flow/ -> flw/", "exit": 1, "why": "gate bites the review's own escaped mutation"}
{"t": null, "stamp": "none", "cmd": "mutation: re-add 'append-only' bullet to repositories/CONTEXT.md", "exit": 1, "why": "deny list bites a restored copy of a root rule; both mutations restored green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py; check_doc_headings.py; vocab.py", "exit": 0, "why": "three doc gates green after the prose edits"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=772f1ea12", "exit": 0, "why": "48 passed, 1 skipped, 96.7 s (static 8.7 s + tests 86.0 s), 3 selected test files"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=772f1ea12", "exit": 0, "why": "1 changed file, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=772f1ea12", "exit": 0, "why": "PASS — 0 introduced (ruff, format, pyrefly, sizes)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 772f1ea12", "exit": 0, "why": "seam gate passed: 3 checks for composition + schema"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census/EXPECTED/reachable/report unchanged; 1 of 4 walls STALE (sabotage, census moved) re-read 47/47 BITE 134.1 s at c7a8b0e96"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 at c7a8b0e96: the one red is the lander's suite receipt (evidence/suite_green.json stale)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "70 tracked logs, 31 red on the LOG rule and 38 on the §10 rule at this base; repo-context-layers-pass2.md is in neither list (0 matches after its §10 gained one row per kit verb)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at 07e7748e4 the census moved again (the work log names tip-audit: 78->79, records 36->37), projection §6 re-quoted 86+84+79+44=293; then sabotage re-read at 0de9b2722 (47/47 BITE, 117.3 s); at e81f2a611 rederive is a clean no-op"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 at e81f2a611, tree clean, 0 of 4 walls STALE; the one red is the lander's suite receipt (suite_green.json read at 7013eb25b)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=772f1ea12 (final)", "exit": 0, "why": "48 passed, 1 skipped, 98.0 s (static 7.2 s + tests 89.2 s), peak 1327 MB, run 20261217T094904-dad0313ca8 at 6fee937ac; the earlier run at e81f2a611 was 95.2 s / 765 MB"}
{"t": null, "stamp": "none", "cmd": "make verify-docs BASE=772f1ea12", "exit": 2, "why": "the scrub step reds on 6 pre-existing home paths in 5 other lanes' work logs + scripts/tests/test_arm_trace.py:75, none in a file this lane touched; citations/headings/vocab/freshness/adr_index/harness_docs all exit 0 run individually"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest harness/tests -q", "exit": 1, "why": "5 failed, 1087 passed, 1 skipped in 197 s; all 5 reproduced at 772f1ea12 in a detached worktree (test_observer, test_product_facts, test_visibility_skip_reason, 2 x test_visibility_vitest_e2e)"}
```

## 1. Where I started, and why there

Read the review JSON (`harness-local/agent-workflow/reviews/repo-context-layers.json`), the brief, the
eight `CONTEXT.md` files, the index, the gate test, `AGENTS.md`, the import-linter block of
`pyproject.toml`, `harness/harness.toml` seams + doc triggers, `backend/app/core/models/README.md`,
`tools.json`, `scripts/fetch_core_models.py`, `scripts/fetch_models.py`, `matte.py`,
`subject_mask.py`, `text_detect.py`, `upscale.py`, and the scout study (c)/(d). The brief's premises
held: base `772f1ea12`, seven lane commits, the four derived conflicts it predicted (all four, none
else). One path the brief names does not exist in the worktree: `reviews/…json` lives under the
gitignored `harness-local/agent-workflow/reviews/`, not `reviews/`.

## 2. The recon that paid, and the recon that did not

- Paid: `git ls-files -s backend/app/core/models/*.onnx` (three blobs: 4 745 517 / 4 866 421 /
  4 574 861 B) + `.gitignore:274` (`/backend/app/core/models/*.onnx`, anchored) — the honest
  statement for blocker 1.
- Paid: `git grep -n 'available()'` showed the core three skip silently through
  `picture_passes.py:149,205,235`; `model_absent` is `matte.py:219` alone.
- Paid: `grep -l '^governs:' docs/*.md | wc -l` → 12 of 56; per-governing-doc `governs=`/`verified=`
  → 4 of 8 index rows have a primary governing doc with neither; `check_doc_freshness.py` prints
  the unverified count at the tip. That is blocker 2's true claim, and it is why I dropped the promised-frontmatter
  sentence instead of naming a count that rots.
- Paid (a blocker-3 catch the review missed): `harness/harness.toml` `[seam_warn]` lists five
  paths — `backend/app/curated/` is not one, so the curated file must not claim a seam check
  there; and the legacy composer's reason vocabulary is `docs/composition.md` §5, not
  `docs/composition-engine.md` (that describes the curated engine).
- Did not pay: `cat docs/composition-engine.md` beyond its headings (~5 s); the curated file never
  points at a reason-code appendix there.

## 3. Decisions, and what decided them

- **Merge, not cherry-pick:** the brief allows both; a merge keeps `fd9ef3687`'s shas readable to the
  reviewer. Reversal trivial.
- **Test rule for shorthand:** a token containing `/` is a repository path from the root (so `flow/`
  fails until spelled out), a bare filename is a root hit or a sibling of the context file (so
  `walk.py` in `composition/CONTEXT.md` is checked and passes, `walk.py` in the index is checked and
  fails → spelled repo-relative), `CONTEXT.md` is exempt as the family name, and a dotted token is a
  filename only for a known source suffix (so `app.features`/`self.user_id` are not paths). Chosen
  over rejecting shorthand outright: the files' body prose stays readable and the check still bites.
- **A deny list for the root rules:** `ROOT_OWNED = ("append-only", "Never log secrets", "404, not
  403", "{kind, code, params}", "Plugins import only the SDK")` over every `CONTEXT.md` and the
  index. It pins the mechanical half of blocker 3 (a restored copy is red); it cannot see a
  paraphrase, and the docstring says so.
- **Omit the unverified count in prose:** "several rows below name a governing doc with no such
  frontmatter today" instead of "4 of 8" — a count in a tracked page rots the day a doc is added;
  the sweep prints it.

## 4. Dead ends, with their price

- The first gate edit kept `.rstrip("/")` before the `/` test, so `flow/` fell through to the
  sibling check and stayed green — ~10 s, caught by running the review's own mutation instead of
  trusting the diff. Fix: hold the raw `path_part`, test `"/" not in path_part`.
- I wrote `` `tools.json` `` (bare) in the new core bullet; the gate then failed it twice, because
  the sibling of `backend/app/core/CONTEXT.md` is `backend/app/core/tools.json` and the real file is
  under `models/`. Correct: the gate caught a real ambiguity, ~20 s.
- I first wrote that the curated layer's seam check is in `harness.toml`; `[seam_warn]` disproved it
  before commit (same as above).
- uv created a fresh empty `.venv` (60 KB, no deps) on the first `uv run`; replaced by a symlink to
  the main clone's `.venv` and added `.venv` to `.git/info/exclude` so `git status` stays clean.

## 5. What I could not find

- `reviews/repo-context-layers.json` at the repo root (it is under gitignored `harness-local/`).
- No owner ruling on followup 3 (115 live prose citations to the three deleted tombstones in 60
  files): left recorded, not touched. Owner rule quoted by the brief: deleted docs default delete,
  git is the archive.

## 6. Where I waited

- `make verify-changed BASE=772f1ea12`: 96.7 s (static 8.7 s + tests 86.0 s, 48 passed, 1 skipped,
  peak 156 MB).
- `rederive.py` re-read the sabotage wall because the merged census moved: 134.1 s, 47/47 BITE.
- No other wait ≥ 30 s.

## 7. What I would delete, and what I would keep

- Deleted (followup 1): the phantom "migration digest" from `backend/app/repositories/CONTEXT.md` —
  no such generated artefact exists; `harness/harness.toml:341`'s "Migration digest regenerates."
  doc-trigger note is the stale seed and belongs to its owner.
- Kept: the eight layer files and the index; the merge of the lane rather than a rewrite.

## 8. What I would tell the next lane, in three lines

1. A `CONTEXT.md` may write a bare sibling filename; anything with a `/` is read from the repository
   root, and `CONTEXT.md` alone is exempt as the family name.
2. Before claiming a gate owns something, read `[seam_warn]`/`[seam_checks]` in
   `harness/harness.toml`: five paths have seams and `backend/app/curated/` is not one of them.
3. Followup 3 (115 prose citations to `docs/composer-design.md`, `docs/layout-and-rendering.md`,
   `docs/paper-page-design.md` in 60 files, including live code comments) is still open and is a
   docs-owner sweep, not a gate fix.

## 9. Honest numbers

- Gate: 149 → 184 lines, 4 tests, 1.45 s warm — **evidenced** (pytest output).
- `verify-changed`: 48 passed, 1 skipped, 96.7 s, peak 156 MB, 3 selected test files at `c7a8b0e96`
  — **evidenced** (run `20261217T092845-be4edac091`).
- Sabotage wall re-read by `rederive.py`: 47/47 BITE, 134.1 s at `c7a8b0e96` — **evidenced**
  (`scripts/tip_stamps.json`).
- `check_doc_freshness`: exit 0; the sweep prints the unverified/verified/look-here counts (not
  quoted — the count changes with every added page) — **evidenced** (exit 0).
- "The prose no longer restates the root rules" — **evidenced** only for the five phrases in
  `ROOT_OWNED`; a paraphrase is **unevidenced** and no gate can see it.
- `tip-audit --require-tip` at `e81f2a611`, clean tree: 69/70, 0 of 4 walls STALE, the one red the
  lander's suite receipt — **evidenced** (command output).
- `harness/tests`: 5 pre-existing reds (reproduced at `772f1ea12` in a detached worktree) —
  **evidenced**; not this lane's.

## 10. Tools I did not use, and why

- `make find` — not_used: the review JSON, the eight `CONTEXT.md` files and the gate test were the
  whole index; `git grep` was narrower for the two config lookups.
- `make explain` — not_used: the review, `docs/harness/HEAD.md` and `docs/harness/MAP.md` already
  said what each verb is.
- `make cost` — not_used: `verify-changed` printed its own peak (156 MB) under the 4000 MB cap.
- `make verdict` — not_used: docs-only diff; no code-owner adjudication asked.
- `make lanes` — not_used: the lane edited three `CONTEXT.md` files already on its own merged
  lane and no product code.
- `make land-suite` / `verify-fast` / `verify-full` — not_run: the brief forbids a lane running
  them; the lander re-reads the suite receipt.
