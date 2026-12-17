# repo-scaffolding-1 — work log

**Wall clock:** 2026-12-17T09:05:00-05:00 → 2026-12-17T11:45:00-05:00 (~2 h 40 min; start time approximate, first commit 09:20)
**Commands:** 27 (LOG rows)   **Guarded seconds:** verify-changed 86.6 s (static 6.8 + tests 77.9) · seam gate 4 checks · rederive/walls refresh in the final derived commit
**Tip at start:** `34d5c55b4` (origin/land/final5); merged `lane/repo-context-layers-pass3` @ `ad1f2b9bd`
**Tip at end:** final derived tip (see git log; worklog commit + derived pins commit)
**Files touched:** 23 tracked (plus STATE.md, worklog and derived pins)

## LOG

```jsonl
{"t": "2026-12-17T09:05:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/repo-scaffolding-1 /tmp/wt-rs1 origin/land/final5", "exit": 0, "why": "worktree at 34d5c55b4"}
{"t": null, "stamp": "none", "cmd": "git merge --no-ff lane/repo-context-layers-pass3 (ad1f2b9bd)", "exit": 0, "why": "4 derived conflicts (STATE.md, docs/projection-layer-design.md, evidence/projection/census.json, scripts/tip_stamps.json); three resolved --ours for the final re-derive, STATE rewritten"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports (base)", "exit": 0, "why": "13 kept, 0 broken at the merged tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py -q (new count gate)", "exit": 0, "why": "6 passed; the stale 176/141 counts were already dropped by pass3's conform, so only the gate was missing"}
{"t": null, "stamp": "none", "cmd": "mutation: append '176 tracked files, 141 top-level entries' to backend/app/curated/CONTEXT.md", "exit": 1, "why": "red-first proof for the count gate: 1 failed, 5 deselected; restored"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_naming.py -q (red-first)", "exit": 1, "why": "stage-rows test failed while the three stage CONTEXT rows were missing (1 failed, 3 passed)"}
{"t": null, "stamp": "none", "cmd": "mutation: add backend/app/curated/contracts/plan.py", "exit": 1, "why": "duplicate-stem ratchet red: {'plan': (2, 3)}; removed"}
{"t": null, "stamp": "none", "cmd": "mutation: append 'from app.core.picture_quality import _hex_rgb' to editor/plan.py", "exit": 1, "why": "private-core test red: [('editor/plan.py', 'app.core.picture_quality', '_hex_rgb')]; restored"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports (after the three contract edits)", "exit": 0, "why": "14 kept, 0 broken; 3 ignored imports each on the engine and flow contracts"}
{"t": null, "stamp": "none", "cmd": "mutation: append 'from app.services import reader' to backend/app/curated/flow/room.py", "exit": 1, "why": "12 kept, 2 broken (engine + flow); restored to 14 kept, 0 broken"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_concepts.py -q -k families_py (red-first)", "exit": 1, "why": "unrecognized arguments: --families-py"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/concepts.py --families-py", "exit": 0, "why": "119 families over 641 modules; plan 5 (last-word), errors 8, prefs 19 (report only)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_agent_context_layers.py backend/tests/test_curated_naming.py -q", "exit": 0, "why": "10 passed after the three stage CONTEXT.md and index rows"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 34d5c55b4 (first run)", "exit": 1, "why": "no domain mapping for touched curated seam paths; added curated = [backend/app/curated/] to [domain_paths]"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "seam gate passed: executed 4 seam check(s) for composition, curated, schema"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_doc_citations.py; harness_docs.py; vocab.py; adr_index.py --check; check_doc_freshness.py", "exit": 0, "why": "all doc gates green; freshness exit 0 (0 expired; 2 pre-existing pointer-only stale rows for docs/data-model.md and docs/postgres-architecture.md)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=34d5c55b4 (first)", "exit": 2, "why": "static red: ruff on new tests + E501; fixed, committed"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=34d5c55b4 (second)", "exit": 2, "why": "size budgets: test_architecture 167/164 and test_concepts 670/640; reverted test_architecture, moved family tests to scripts/tests/test_concept_families.py"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 34d5c55b4", "exit": 0, "why": "5 changed files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4", "exit": 0, "why": "PASS — 0 introduced, 0 pre-existing; ruff/format/pyrefly exit 0 on both sides"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (pre-worklog)", "exit": 0, "why": "census updated; EXPECTED 173->174; reachable 305->306; §6 re-quoted 89+87+94+44 = 314; §3 concepts.py 698->688; wall refresh skipped on dirty tree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed after the §3/§6 re-quote"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=34d5c55b4 (final content tree)", "exit": 0, "why": "178 passed, 1 skipped, 0 failed; 86.6 s (static 6.8 + tests 77.9); 12 selected test files; run 20261217T164227-3fe74540e4"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (pre-worklog)", "exit": 2, "why": "69/74 at 7fd4e78b4, tree clean: the lander's suite receipt + 4 walls STALE from the changed inputs (sabotage, parameter-proofs, scenarios, parity)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (final, after worklog+STATE)", "exit": 0, "why": "census/§6 re-derived at the worklog commit (tip-audit 95/48, §6 315); wall stamps refreshed at 4659754cf"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree, final)", "exit": 0, "why": "clean no-op at 6a5d6f260: census unchanged, report --check green, 0 of 4 walls to re-read"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip (final at 6a5d6f260)", "exit": 2, "why": "69/70, 0 of 4 wall(s) STALE, tree clean; the one red is the lander's suite receipt (evidence/suite_green.json read at 99eede796287)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "first run named repo-scaffolding-1.md (no `lane start` row); fixed the opening row, re-run confirms the remaining reds are pre-existing at base"}
```

## 1. Where I started, and why there

Read the brief (`harness-local/agent-workflow/briefs/repo-scaffolding-1.md`), `docs/harness/HEAD.md`, the
scout study (`harness-local/agent-workflow/records/studies/repo-scaffolding-scout-2026-12-17.md` §5/§6/§7/§8.1),
`AGENTS.md`, `pyproject.toml` `[tool.importlinter]`, `harness/harness.toml`, `scripts/concepts.py`,
`scripts/check_sizes.py`, `scripts/tests/test_agent_context_layers.py` and `docs/agent-context/README.md`.
Created `/tmp/wt-rs1` from `origin/land/final5` @ `34d5c55b4`, merged `lane/repo-context-layers-pass3` @
`ad1f2b9bd` and resolved the four derived conflicts: `--ours` for `census.json`,
`docs/projection-layer-design.md` and `scripts/tip_stamps.json` (re-derived at the final commit), STATE
rewritten for this lane.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/tree_source.py` and `scripts/rederive.py` before touching the derived pins (the
clean-tree/commit order explained every red that followed); measuring the tree instead of trusting the
brief's counts — `backend/app/curated` carries **27** duplicate stems over 56 files, not 30, and 3 private
`app.core` names in `flow/accent.py` (not 2), because other land-train branches changed the tree; checking
`scripts/size_budgets.json` before editing `scripts/concepts.py` (698/698) and the two test files
(`test_architecture.py` 164/164, `test_concepts.py` 640/640), which decided the split into
`scripts/concept_families.py` and `scripts/tests/test_concept_families.py` before writing a line.
Did not pay: grepping the scout study's section headers and then reading its section bodies again (the
176 KB study is indexed by `ctx_search`, and the brief already quotes the actionable rows).

## 3. Decisions, and what decided them

- **`--families-py` lives in a new module.** `scripts/concepts.py` sits at its recorded 698-line budget;
  moving the Svelte `families()` and the new Python report into `scripts/concept_families.py` (90 lines)
  kept `concepts.py` at 688 lines and gave the two reports one owner. The CLI stays in `concepts.py`.
- **The `--families-py` family key is the last stem word**, mirroring the Svelte last-CamelCase-word
  signal, so `plan.py`/`page_plan.py`/`desk_plan.py` and `*_memo.py` appear together; the probe's old
  numbers (plan 3, errors 6) were exact-stem counts on another tree — reported measured numbers instead.
- **Ratchet allow-lists carry today's measured values only.** Duplicate stems are a `{stem: count}` map
  (grown reds; fell reds asking to shrink), private core names a `{(stage file, module): names}` map
  (same both directions), unrowed stages a set (4 remaining stages). Additive, green on day one.
- **Import-linter contracts**: `flow` and the new engine contract forbid the app layers and `app.core`
  with the three real `flow -> app.core` edges named in `ignore_imports`; `app.curated.dev` is excluded
  from the engine contract by omission and a comment (it reads `app.config`/`app.db` in `dev/outcomes.py`).
  The editor contract is renamed to "imports facts and contracts only" and its comment says why
  `facts` is allowed. `REQUIRED_CURATED_CONTRACTS` lives in `test_curated_naming.py` because
  `test_architecture.py` has 164/164 lines with no room and no budget raise is allowed.
- **Seam mapping**: adding `backend/app/curated/` to `warn_paths` needed `curated = ["backend/app/curated/"]`
  in `[domain_paths]`; the gate refused on the first run and said so.
- **Stale doc triggers**: removed only the missing paths (`backend/app/decision/` and
  `backend/app/core/layout/`); kept `backend/app/features/` (1 file, `__init__.py`, still a declared §12
  seam) and `frontend/src/lib/renderers/`. `features/` being a placeholder is why the `spec` row stays.

## 4. Dead ends, with their price

- Adding the three new contract names to `backend/tests/test_architecture.py::REQUIRED_CONTRACTS`
  redded `check_sizes --changed` (167/164) and `--write` refuses a raise; reverted and moved the guard
  into the new `test_curated_naming.py`.
- Keeping the new `--families-py` test in `scripts/tests/test_concepts.py` redded its 640 budget; moved
  the two family-report tests to `scripts/tests/test_concept_families.py` (the index tests stay).
- `--check` on the concepts ledger compares HEAD's copy of `docs/concepts.md` with the HEAD tree's
  render, so it stays red until the regenerated ledger is committed; committing it fixed the test.

## 5. What I could not find

- No consumer in the repo calls `--families-py` yet beyond the brief; the scout's counterexample was
  `make who` retired for having no invoker. It is at least named in `scripts/concepts.py`'s docstring,
  `docs/concepts.md`'s header, and `docs/review-rubric.md`'s Reuse scenario (a reader, so far).
- No test pins the *number* of import-linter contracts; missing contracts red through the named
  `REQUIRED_CURATED_CONTRACTS` guard in `test_curated_naming.py`, not through a count.

## 6. Where I waited

- `make verify-changed BASE=34d5c55b4` took 86.6 s (77.9 s tests) at the content tree; the seam gate
  ran 4 checks (composition, curated, schema). No wide gate (`land-suite`, `verify-fast`, `verify-full`)
  was started.

## 7. What I would delete, and what I would keep

Keep: the measured allow-lists (they made "new duplicate" and "new private import" bite by mutation);
the `ignore_imports` exceptions named at the contract rather than hidden in prose.
Delete (after the land queue): the 27 duplicate-stem entries themselves — the ratchet only shrinks.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/check_sizes.py --changed <base>` before editing `concepts.py`, `test_architecture.py` or test_concepts.py; all three sit at their exact recorded budget.
2. Derived pins (census, EXPECTED, reachable, report, stamps) move with new tests/docs; rederive twice — once dirty (pins), commit, once clean (report + walls).
3. The stale count the brief sent me to drop was already dropped by pass3's conform; the gate that keeps it dropped is the new test in `test_agent_context_layers.py`.

## 9. Honest numbers

- Duplicate stems measured in `backend/app/curated/`: **27** stems / 56 files (allow-list written from this run; brief said 30).
- Private `app.core` names in curated stages: **3** (`flow/accent.py` from `app.core.picture_quality`).
- `uv run lint-imports`: **14 kept, 0 broken** (was 13 kept, 0 broken; 3 ignored imports each on engine + flow); mutation with `from app.services import reader` in `flow/room.py` → **12 kept, 2 broken**, restored.
- Seam gate at `34d5c55b4`: **passed**, 4 seam checks for composition + curated + schema.
- `check_sizes --changed 34d5c55b4`: **0 over budget, 0 over ceiling**; `scripts/concepts.py` 688/698.
- `static_delta --base 34d5c55b4`: **PASS**, 0 introduced, 0 pre-existing.
- `verify-changed BASE=34d5c55b4`: **green**, 178 passed, 1 skipped, 0 failed, 86.6 s, 12 selected test files, run `20261217T164227-3fe74540e4`.
- Census at the content tip: universe 96; wall refresh at 4659754cf re-read sabotage 47/47 BITE (115.9 s), parameter-proofs 17/17 (47.3 s), scenarios 49 (5.4 s), parity 76 passed (9.8 s). Consumers explain 89 / selftest 87 / tip-audit 95 / scorecard 44; §6 sum **315** (was 305), §3 `scripts/concepts.py` 688 (was 698); EXPECTED 174, reachable 306.
- `tip-audit --require-tip` at the final commit (`6a5d6f260`): **69/70**, 1 red — the lander's suite receipt (`evidence/suite_green.json` read at 99eede796287); 0 of 4 walls STALE, tree clean. At the pre-worklog tip (`7fd4e78b4`) it was 69/74 with 4 stale walls, now re-read.
- `make log-lint`: 37 red of 81 tracked logs before the fix, **36** after (all pre-existing at base; ours cleared).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief and the scout study already named the files; `git grep` was narrower for the contract and seam rows.
- `make explain` — not_used: `docs/harness/HEAD.md` and the failure messages named every gate and its fix.
- `make cost` — not_used: `verify-changed` and `rederive` printed their own timings and peaks under the cap.
- `make verdict` — not_used: no suite receipt asked for adjudication in a lane; the lander runs it.
- `make lanes` — not_used: no claim was needed for this new worktree branch; the lane owns its files.
- `make land-suite`, `make verify-fast`, `make verify-full` — not_run: the brief forbids them in a lane;
  the lander's suite receipt is the one tip-audit red that stays.
- `make walls-refresh` — not_used by hand: `rederive.py` ran its last step on the clean tree and re-read
  the four stale walls itself.
