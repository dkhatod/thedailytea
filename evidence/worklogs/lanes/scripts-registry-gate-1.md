# scripts-registry-gate-1 — work log

**Wall clock:** 2026-12-17T19:23:13-05:00 → 2026-12-18T01:05:00-05:00 (~340 min incl. a VPN pause)   **Commands:** ~60   **Guarded seconds:** ~1200 (walls 280 s, verify-changed 167 s, harness/tests 300 s)
**Tip at start:** 682f0295c   **Tip at end:** (this commit)   **Files touched:** 22

## LOG

```jsonl
{"t": "2026-12-17T19:23:13-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~19:26", "stamp": "derived", "cmd": "git coworktree add -b lane/scripts-registry-gate-1 /tmp/wt-srg1 origin/land/final5", "exit": 0, "why": "own worktree at 682f0295c"}
{"t": "~19:30", "stamp": "observed", "cmd": "ls scripts/*.py | wc -l && wc -l scripts/*.py", "exit": 0, "why": "measured 185 top-level scripts, 64,112 lines — brief said 182/63,543"}
{"t": "~19:36", "stamp": "derived", "cmd": "sweep: AST edges (reachable_edges) + literal path citations in docs/CI/Makefile/selftest", "exit": 0, "why": "0 zero-caller scripts; 5 brief-literal candidates all imported by live gates; reachable orphan 0"}
{"t": "~19:45", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_scripts_inventory.py -q", "exit": 0, "why": "17 passed on the real tree + scratch-tree reds"}
{"t": "~19:52", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "inventory step wired in rederive_docs (rederive.py at its 214-line budget was not touched)"}
{"t": "~20:00", "stamp": "observed", "cmd": "mutation: add scripts/zz_lane_probe.py unregistered -> --gate exit 1; add row -> ceiling red only; delete + row -> exit 0, 17 passed", "exit": 0, "why": "the gate and the ratchet both bite, and add + delete is green"}
{"t": "~20:05", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --write <paths> && check_doc_citations/harness_docs/vocab/check_read_cut", "exit": 0, "why": "budgets recorded, doc gates green (read-cut reds pre-exist at base)"}
{"t": "~20:40", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_train_derived_docs.py::test_the_real_train_resolves...", "exit": 1, "why": "census pin stale in the train tree: STATE.md counted as a consumer; rederive ran the inventory after the census"}
{"t": "~21:00", "stamp": "derived", "cmd": "census.py: STATE.md not a consumer (778 -> 777 lines); rederive_docs: inventory before census; train test green (75.7 s)", "exit": 0, "why": "the two intertwined defects fixed inside their budgets"}
{"t": "~01:00", "stamp": "derived", "cmd": "git merge --no-edit origin/land/final5 (18fa51fe7)", "exit": 0, "why": "floor moved 271 commits; 9 derived conflicts resolved to the floor then rederived"}
{"t": "~01:10", "stamp": "derived", "cmd": "register rows + 6 dated [[raise]] rows for the floor's 6 new scripts; ceiling 186 -> 192", "exit": 0, "why": "check_perf, check_perf_rules, explain_non_gates_probes, explain_provenance_perf, sabotage_catalogue_perf, vulture_ratchet"}
{"t": "~01:20", "stamp": "observed", "cmd": "rederive.py at clean tree: walls sabotage 59/59 (195 s), parameter-proofs 17/17 (128 s), scenarios 49 (6 s) re-read at 06d82fbbc", "exit": 0, "why": "census + size_budgets + concepts moved; 0 of 4 walls stale after"}
{"t": "~01:30", "stamp": "observed", "cmd": "verify_changed.py --base 18fa51fe7; check_sizes --changed 18fa51fe7; static_delta --base 18fa51fe7; harness.py check --fail-on-seam", "exit": 0, "why": "143 passed 1 skipped 0 failed; sizes rc 0; static PASS; seam 0 touches"}
{"t": "~01:40", "stamp": "observed", "cmd": "pytest harness/tests -q", "exit": 1, "why": "1114 passed, 1 skipped, 1 failed — test_product_facts pin, reproduced on the floor 18fa51fe7 (pre-existing)"}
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
- Inventory step runs BEFORE the census; the census excludes root `STATE.md` (transient lane page).

## 4. Dead ends, with their price

- Writing the inventory writer into `rederive.py` and the derived path into `land_train.py` —
  both refused by `size_pins` (239 > 214, 682 > 681): reverted, moved to `rederive_docs.py`
  (no recorded budget row) at a cost of ~15 minutes.
- Counting `evidence/` worklog mentions and root `STATE.md` as doc callers: evidence inflated the
  census to 144 KB and blessed paths; STATE.md made the train census depend on one lane's prose.
- rederive on a clean tree skips report/stamps when the pin writers just dirtied it — two runs
  (or a dirty-then-clean cycle) are required; the 278 s wall refresh is the cost of touching
  census.json/size_budgets.json.

## 5. What I could not find

Any dead top-level script: 0 under any predicate tried (reachable orphan, AST edges, literal
citations, brief's literal filter minus script callers → 5 libraries with live importers).

## 6. Where I waited

Three wall refreshes (sabotage 195 s, parameter-proofs 128 s, scenarios 6 s) and `harness/tests`
(300 s) and `verify-changed` (167 s).

## 7. What I would delete, and what I would keep

Keep: the register row for every script, the `[[raise]]` door, the scratch-tree tests.
Keep also the census fix (`STATE.md` not a consumer). What would later delete: the flat role-blind
paths (a `scripts/gates|views|probes` move is the renames lane's), and the pre-existing product-fact
pin red on the floor (not mine).

## 8. What I would tell the next lane, in three lines

1. `rederive.py`/`land_train.py`/`test_rederive.py` are at hard line budgets — put a new pin in
   `rederive_docs.py` (its `PATHS` is `land_train.DERIVED`).
2. The register's gate is `uv run python scripts/scripts_inventory.py --gate`; `--check` is the
   pin-writer drift check `rederive_docs._step` calls; `--write` never touches the ceiling.
3. A new top-level script retires one or records a dated `[[raise]]`: the ceiling is 192.

## 9. Checks

See STATE.md "Checks at the final tree" (owning tests, verify-changed, sizes, static, seam,
rederive at the final commit, tip-audit, log-lint).

## 10. Tools I did not use, and why

- `make find` — `not_needed`: the brief named every file and the worktree was already created.
- `make explain` — `not_needed`: the gate/non-gate split came from `explain_gates.py` and
  `explain_non_gates.py` directly while classifying roles.
- `make cost` — `not_run`: nothing was priced up front; heaviest selections were measured after
  (harness/tests 300 s, verify-changed 167 s).
- `make verdict` — `not_needed`: the owning tests, static delta and sizes answered per change.
- `make lanes` — `not_used`: single-lane worktree, no path claim taken.
