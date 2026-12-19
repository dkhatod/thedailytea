# view-claims — work log

**Wall clock:** 2026-12-16T11:08:35-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 97479997c   **Tip at end:** 97479997c   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T11:08:35-05:00", "stamp": "observed", "cmd": "make lane-start LANE=view-claims", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_claims.py -q", "exit": 1, "why": "red first: claims view absent (6 failed)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py claims --full > /tmp/vc.out; uv run python harness/bin/claims.py > /tmp/cc.out; cmp /tmp/vc.out /tmp/cc.out; wc -c /tmp/vc.out", "exit": 0, "why": "byte-identity: 504 B"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "census re-derive: view.py 405 L, ir +claims/lanes_ledger, tip-audit consumers 47/24/3/10/10 (base drift at 97479997c also re-derived)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_projection_census.py -q", "exit": 0, "why": "10 passed"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pyrefly check . --project-excludes harness-local/\\*\\* --project-excludes frontend/scripts/\\*\\*", "exit": 0, "why": "0 / 0 / 0"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py claims --full > /tmp/vc.out; .venv/bin/python harness/bin/claims.py > /tmp/cc.out; cmp /tmp/vc.out /tmp/cc.out", "exit": 0, "why": "cmp identical, 504 B"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python harness/bin/claims.py --file /tmp/claimprobe2/claims.jsonl (corrupt copy) -> exit 2; view.main claims brief/full/json/map at that root -> 2/2/2/2", "exit": 0, "why": "real temp-root red-store probe, four modes"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_view_claims.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "62 passed on a clean tree"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q", "exit": 0, "why": "parity trio 76 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed land/final5", "exit": 0, "why": "64 changed, 0 over budget, 1 over ceiling (census.py 929 recorded debt)"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh (twice: 4 walls at 41f2e9b0f, then knob-proofs re-read green at dccd2b70f)", "exit": 0, "why": "stamps current; knob-proofs 17/17 proved"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/report.py --check", "exit": 0, "why": "report matches"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/tip_audit.py --require-tip", "exit": 0, "why": "60/60 pass, 409 B, 0 stale, tree clean"}
{"t": null, "stamp": "none", "cmd": "git rebase origin/land/final5 (6f6c48204) — 6 commits; conflicts in doc/census.json/census.py/STATE/tip_stamps resolved by re-derive at the rebased tip", "exit": 0, "why": "rebased onto 6f6c48204 (after b2830ef7c), knob->parameter rename kept, generated files re-derived"}
{"t": null, "stamp": "none", "cmd": "uv run python evidence/projection/census.py", "exit": 0, "why": "IR regex for lanes_ledger narrowed to code references (import/quoted literal), so view.py and evidence.py drop the prose-only hit; claims why kept in the 929-line budget; walls baseline 409->413 after parameter-proofs rename"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py claims --full > /tmp/vc.out; .venv/bin/python harness/bin/claims.py > /tmp/cc.out; cmp /tmp/vc.out /tmp/cc.out; wc -c /tmp/vc.out", "exit": 0, "why": "unchanged: byte-identical 504 B; brief 42 B with newline; json 8 rows"}
{"t": null, "stamp": "none", "cmd": "temp-root corrupt register probe: harness/bin/claims.py --file exit 2; view claims brief/full/json/map exit 2/2/2/2", "exit": 0, "why": "exit parity unchanged"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_view_claims.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "62 passed"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q", "exit": 0, "why": "parity trio 76 passed"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pyrefly check . --project-excludes harness-local/** --project-excludes frontend/scripts/**", "exit": 0, "why": "0 / 0 / 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed land/final5", "exit": 0, "why": "6 changed files, 0 over budget (census.py 929 recorded ceiling debt)"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "4/4 green at 5f35fb55f: sabotage 41/41, parameter-proofs 17/17, scenarios 49, parity 76"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "63/63 pass, 0 of 4 walls STALE, 413 B"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/report.py --check", "exit": 0, "why": "report matches this tree"}
```

## 1. Where I started, and why there

`origin/land/final5` at `97479997c`, which already carries `scripts/view.py` with `census`,
`walls`, `failures`. Design §4 lists 13 named views (the brief says 12): `walls`, `config`,
`census`, `failures`, `reviews`, `claims`, `adoption`, `taxonomy`, `index`, `upkeep`, `facts`,
`verdict`, `report`. Done before this lane: `census` (folds 5), `walls` (2), `failures` (2).
Chosen next: **`claims`** -- folds `harness/bin/claims.py` + `scripts/lanes.py` (2 orphans), reads
`claims.jsonl`, the tracked store the brief names as corruptible; `--file` lets a real temp-root
copy be corrupted with no mock.


## 2. The recon that paid, and the recon that did not

Priced the five remaining multi-orphan views from design §4 (13 named views, not 12):
`adoption` (5) reads the private `.cache/tdt-visibility` lake -- unsafe to corrupt, no tracked
path; `taxonomy` (2) reads `harness/report/test-taxonomy-queue.json` but the page is printed by
`test_taxonomy.py` (not an orphan) and `test_health.py` does not read the queue; `index` (2) is
two unrelated pages (`concepts` over docs/concepts.md, `reachable` over pins); `report` (2) reads
a directory of captured sources plus the receipts lake via scorecard. `claims` (2) reads
`claims.jsonl`, tracked and named in the brief as corruptible, and `harness/bin/claims.py --file`
takes a path so a temp-root corruption is a real probe with no mock. Also found the base at
`97479997c` had a stale census consumer count (tip-audit 47/24/3/10/10 vs doc 45/24/2/10/9),
confirmed in a detached worktree before touching anything.


## 3. Decisions, and what decided them

- `--full`/`--map` captures `claims.main(["--file", <root>/claims.jsonl])`'s own stdout and exit
  code with `redirect_stdout`: `cmp` against `harness/bin/claims.py` is identical (504 B, exit 0).
  `--brief` is the resolved line (41 B <= 512 B); `--json` is one row per prediction with
  `kind,id,lane,confidence,written,expires,verdict,resolved`; the exit code is claims' (0 with
  predictions, 2 no register or none that parses) in every mode.
- `reads=("claims.jsonl",)` only: `store_problem` checks files under the measured root, and
  `scripts/lanes.py`'s shared ledger lives in `<git-common-dir>/tea-lanes` (or
  `$TDTOBS_LANES_DIR`) outside it. The docstring's "What `claims` cannot see" says so: the lanes
  half stays `make lanes`.
- `full_budget_bytes=504` pinned to the first measured page; a new register row or a judged
  claim moves it (update the row), the same ratchet `failures` pins at 7051 B.
- Pass 2 correction: the view always read only `claims.jsonl` (`reads=("claims.jsonl",)`), yet
  three places said it folded the `scripts/lanes.py` ledger: census `IR` matched prose `tea-lanes`
  in the docstring, the test docstring, and doc §4's `Folded 2`. Fixed the claims, not the view:
  `IR["lanes_ledger"]` now matches code references (quoted literal or `lanes_ledger` import), the
  test docstring and §4 row name the ledger unread, and `Folded 2` is qualified as §4's design
  grouping of two orphans while `make lanes` stays the ledger's page.


## 4. Dead ends, with their price

- `taxonomy` looked cleanest on paper but `test_taxonomy_report.py` has no CLI; its page is
  `test_taxonomy.py --report`, and `test_health.py` never reads the queue (recon ~4 min).
- `knob-proofs` read red during the first `make walls-refresh` (16 proved, 1 red) and green when
  re-run by hand and on the second refresh (17/17): recorded green at `dccd2b70f`; the first red
  read is in `tip_stamps.json` history only.


## 5. What I could not find

No recorded baseline for claims' page in `census.json`; pinned on the view row (504 B), like
`failures` did for escapes. `writen` field `written` etc. come straight from the register rows.


## 6. Where I waited

Nothing waited on a human. Time went to the 136 s view-test suite (fresh interpreter per `_run`)
and two wall re-reads (sabotage 112 s + knob-proofs 56 s).


## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines

The next multi-orphan view (`adoption` 5, `taxonomy` 2, `index` 2, `report` 2) all read either
the private lake or two unrelated pages; check the page renderer exists before picking.
Run `census.py` both before and after your worklog is tracked: a worklog naming `tip-audit`
moves its records count by one. `walls-refresh` re-reads only what moved or was red elsewhere.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
