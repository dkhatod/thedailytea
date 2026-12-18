# scripts-registry-gate-1 — work log

**Wall clock:** 2026-12-17T19:23:13-05:00 → 2026-12-17T20:20:00-05:00 (~57 min)   **Commands:** ~35   **Guarded seconds:** ~120
**Tip at start:** 682f0295c   **Tip at end:** (this commit)   **Files touched:** 18

## LOG

```jsonl
{"t": "2026-12-17T19:23:13-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~19:26", "stamp": "derived", "cmd": "git coworktree add -b lane/scripts-registry-gate-1 /tmp/wt-srg1 origin/land/final5", "exit": 0, "why": "own worktree at 682f0295c"}
{"t": "~19:30", "stamp": "observed", "cmd": "ls scripts/*.py | wc -l && wc -l scripts/*.py", "exit": 0, "why": "measured 185 top-level scripts, 64,112 lines — brief said 182/63,543"}
{"t": "~19:36", "stamp": "derived", "cmd": "sweep: AST edges (reachable_edges) + literal path citations in docs/CI/Makefile/selftest", "exit": 0, "why": "0 zero-caller scripts; 5 brief-literal candidates all imported by live gates; reachable orphan 0"}
{"t": "~19:45", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py -q", "exit": 0, "why": "17 passed on the real tree + scratch-tree reds"}
{"t": "~19:52", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "inventory step wired in rederive_docs (rederive.py at its 214-line budget was not touched)"}
{"t": "~20:00", "stamp": "observed", "cmd": "mutation: add scripts/zz_lane_probe.py unregistered -> --gate exit 1, 4 tests red; add row -> ceiling red only; delete + row -> exit 0, 17 passed", "exit": 0, "why": "the gate and the ratchet both bite, and add + delete is green"}
{"t": "~20:05", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --write <4 paths> && check_doc_citations/harness_docs/vocab/check_read_cut", "exit": 0, "why": "budgets recorded, doc gates green (read-cut reds pre-exist at base)"}
```

## 1. Where I started, and why there

The brief's premise ("delete zero-caller dead ones") looked suspect on a tree whose
`scripts/reachable_pins.json` already reports orphan 0, so the first measurement was the census:
185 top-level `scripts/*.py`, 64,112 lines, 69 behind a real Makefile recipe line, 54 with a
`harness/selftest.toml` row, 0 unreferenced. The second was `harness/core/registry.py`: the
tree's existing "which files count as commands" scan covers only recipe-run `scripts/*.py`, which
is exactly the 116-script blind spot this lane closes.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/reachable.py`, `reachable_graph.py` and `reachable_edges.py` — reusing
`script_commands`, `makefile_recipes`, `code_edges` and `reachable.inspect` kept the inventory's
callers on the tree's one owner of invocation edges and answered "who calls this" exactly.
Not paid: a first naive token scan over 3,430 files per script timed out at 120 s; one inverted
token index answered in ~2 s.

## 3. Decisions, and what decided them

- Register data in `harness/scripts.toml` (roles + owners + ceiling), census in
  `scripts/scripts_inventory.json` (derived), gate logic in `scripts/scripts_inventory.py` — three
  responsibilities, one owner each.
- Registration = `script_commands` (a real recipe line) OR a row with role + owner — the brief's
  OR, with the make-verb half delegated to the existing owner rather than re-grepped.
- Ratchet: `ceiling <= base_ceiling + len([[raise]])`, every raise dated with a why; `--write`
  never touches the register. Slack is allowed (a deletion frees a slot).
- The pin writer lives in `rederive_docs.py` because `rederive.py` (214 lines), `land_train.py`
  (681) and `test_rederive.py` (121) are at their recorded budgets; `rederive_docs.PATHS` already
  feeds `land_train.DERIVED`.
- Paths stay flat: `repo-scaffolding-2-renames` has not landed (no `gates/`/`views/`).

## 4. Dead ends, with their price

- Writing the inventory writer into `rederive.py` and the derived path into `land_train.py` —
  both refused by `size_pins` (239 > 214, 682 > 681): reverted, moved to `rederive_docs.py`
  (no recorded budget row) at a cost of ~15 minutes.
- Counting `evidence/` worklog mentions as doc callers inflated the census to 144 KB and would
  let a note about a retirement bless a path; docs callers are documentation only (120 KB, 283
  doc entries).

## 5. What I could not find

Any dead top-level script: 0 under any predicate tried (reachable orphan, AST edges, literal
citations, brief's literal filter minus script callers → 5 libraries with live importers).

## 6. Where I waited

Nothing long: slowest single command was `test_land_train.py` + own tests (64 s, 91 tests).

## 7. What I would delete, and what I would keep

Keep: the register row for every script, the `[[raise]]` door, the scratch-tree tests.
Would later delete: the duplication between the register row's role and MAP's Roles paragraph has
none — MAP points at the register; the only debt is 32 library-only scripts whose meaning is only
readable in their importer (a `scripts/gates|views|probes` move is the renames lane's).

## 8. What I would tell the next lane, in three lines

1. `rederive.py`/`land_train.py`/`test_rederive.py` are at hard line budgets — put a new pin in
   `rederive_docs.py` (its `PATHS` is `land_train.DERIVED`).
2. The register's gate is `uv run python scripts/scripts_inventory.py --gate`; `--check` is the
   pin-writer drift check `rederive_docs._step` calls.
3. A new top-level script retires one or records a dated `[[raise]]`: the ceiling is 186.

## 9. Checks

See STATE.md "Checks at the final tree" (owning tests, verify-changed, sizes, static, seam,
rederive at the final commit, tip-audit, log-lint, review).

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named every file and the worktree was already created.
- `make explain` — `not_needed`: the gate/non-gate split came from `explain_gates.py` and
  `explain_non_gates.py` directly while classifying roles.
- `make cost` — `not_run`: nothing heavy ran (heaviest selection 64 s, 91 tests).
- `make verdict` — `not_needed`: the owning tests, static delta and sizes answered per change.
- `make lanes` — `not_used`: single-lane worktree, no path claim taken.
