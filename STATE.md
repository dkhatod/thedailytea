# STATE — lane scripts-registry-gate-1

**Status: complete on branch `lane/scripts-registry-gate-1` (no merge, no push).**
Base: origin/land/final5 @ 682f0295c. Worktree: /tmp/wt-srg1.
Brief: harness-local/agent-workflow/briefs/scripts-registry-gate-1.md.
Worklog: evidence/worklogs/lanes/scripts-registry-gate-1.md.

## What changed
- **`harness/scripts.toml`** (new, 12.7 KB): the scripts/ register — one row per top-level
  `scripts/*.py` with `role` (docs/harness/MAP.md's set: gate 40 · view 33 · probe 20 · library 93)
  and `owner` (harness 82 · lake 34 · landing 24 · docs 13 · product 11 · composition 9 · sizes 7 ·
  corpus 6), plus the count ratchet `ceiling = base_ceiling = 186` and the dated `[[raise]]` door.
- **`scripts/scripts_inventory.py`** (new, 466 lines, role gate): registration rule
  (`harness.core.registry.script_commands` — a real Makefile recipe line — OR a register row with
  role + owner), phantom/role/owner checks, the ratchet (`count <= ceiling <= base + len(raises)`,
  each raise dated with a why), the derived census (`--write`/`--check`), and `--gate`.
- **`scripts/scripts_inventory.json`** (new, generated): name, role, owner, lines, make targets,
  selftest rows, callers (Makefile/scripts/tests/docs/CI), test file, reachability verdict,
  last-change date for all 186 top-level scripts.
- **`scripts/tests/test_scripts_inventory.py`** (new, 225 lines): the gate — real-tree green (17
  tests) and scratch-tree reds for unregistered, missing role/owner, phantom row, over-ceiling,
  silent ceiling bump, dated raise door, add + delete green, `--write` never touches the register.
- **`scripts/rederive_docs.py`** + **`scripts/tests/test_rederive_docs.py`**: the census is an 11th
  derived pin (last in POST, so it reads the final docs); `PATHS` already feeds
  `land_train.DERIVED`, so a train resolves a conflict on it mechanically. `rederive.py`,
  `land_train.py` and `test_rederive.py` are at their recorded line budgets and were NOT touched.
- **Docs**: `docs/harness/MAP.md` — population paragraph now points at the register/census (no
  rotted counts), Naming names the register as role's owner, new **Graduation** section
  (experiment → registered probe → gate → retire; pointer-style per ADR-0196);
  `scripts/CONTEXT.md` — role/owner pointer + the register's gate command; `HOWTO-tooling.md` —
  "Ten pins" → "Eleven pins" with the scripts census named (both copies).

## Findings against the brief (measured, not assumed)
- **State at 682f0295c is 185 top-level `scripts/*.py` / 64,112 lines (186 with the new script /
  64,584), not 182 / 63,543** — measured `ls scripts/*.py | wc -l` and `wc -l scripts/*.py`.
- **Zero-caller deletions: none.** `scripts/reachable.py` already holds orphan = 0, and a precise
  sweep (AST import/argv edges via `reachable_edges`, literal `scripts/<name>.py` citations in
  docs, CI, Makefile recipe lines, selftest rows) finds 0 scripts with no caller of any kind. The
  brief's literal filter (no make target, no selftest row, no test, no doc/brief mention) selects 5
  — `base_refusal`, `concept_scan`, `explain_discovery_pages`, `owns_index`, `reds_report` — and
  every one is imported by live gate scripts (`verify_changed`/`static_changed`, `concepts`,
  `explain_non_gates`, `owns`, `reds`), so deleting any breaks an importer; all 5 are registered
  as `role = "library"`. 32 scripts have no make/test/doc/CI caller and all 32 are imported or
  invoked by another script.
- **Role subdirs NOT moved**: `repo-scaffolding-2-renames` has not landed (no `scripts/gates/`,
  `scripts/views/`); paths stay flat and the role lives in the register row.
- **`rederive.py` / `land_train.py` / `test_rederive.py` sit at their exact line budgets**
  (214/681/121), so the new pin lives in `rederive_docs.py` (no recorded budget row) and its
  `PATHS` already feeds `land_train.DERIVED`.

## Numbers
- Top-level scripts: 185 → **186** (+466 lines new script, +6 lines in rederive_docs/test files;
  64,112 → 64,584 lines); deletions 0 files / 0 lines.
- Registered under the new rule: 69/185 = 37.3% before (make-verb scripts only; no register
  existed) → **186/186 = 100%** with role + owner. Make verbs: 69 (37.1% of 186).
- Ratchet: `ceiling = base_ceiling = 186`, `raises = []`.
- Zero-caller: 0; `reachable.py` orphan 0 → 0; manual 9, one-shot 1 unchanged.
- Gate mutations on the real tree: new unregistered script → `--gate` exit 1 naming it and 4 tests
  red (unregistered, ceiling, drift, census completeness); row added for it → only ceiling red
  (1 failed, 16 passed); delete it + row → exit 0, 17 passed.

## Checks at the final tree
(filled after the final commit — see the worklog)
