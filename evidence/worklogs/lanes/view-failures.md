# view-failures — work log

**Wall clock:** 2026-12-16T08:24:47-05:00 → (close)   **Commands:** see LOG   **Guarded seconds:** see LOG
**Tip at start:** 69b1bf131   **Tip at end:** 8bcef99e2 (final state commit adds worklog/STATE only)   **Files touched:** scripts/view.py, scripts/tests/test_view.py, scripts/tests/test_view_failures.py, evidence/projection/census.json, docs/projection-layer-design.md, STATE.md, this worklog

## LOG

```jsonl
{"t": "2026-12-16T08:24:47-05:00", "stamp": "observed", "cmd": "make lane-start LANE=view-failures", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py -q", "exit": 1, "why": "red first: failures view absent"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py failures --full > /tmp/view-full.out; .venv/bin/python scripts/escapes.py > /tmp/esc-full.out; cmp /tmp/view-full.out /tmp/esc-full.out", "exit": 0, "why": "byte-identity"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 1, "why": "green except stale census.json"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python evidence/projection/census.py", "exit": 0, "why": "census re-derive"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/ruff check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py && .venv/bin/ruff format --check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py", "exit": 0, "why": "static"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/pyrefly check scripts/view.py scripts/tests/test_view.py scripts/tests/test_view_failures.py", "exit": 0, "why": "types"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/check_sizes.py --changed origin/land/final5", "exit": 0, "why": "sizes"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/report.py --check", "exit": 0, "why": "report currency"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "walls"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "walls audit"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q", "exit": 0, "why": "final green: 50 passed"}
```

## 1. Where I started, and why there

`origin/land/final5` at `827547202` does **not** carry `scripts/view.py`: `lane/view-verb`
(`a6476f206`) is the merge-base-equal child of `827547202` but not landed. This lane bases off
`land/final5`, merges `lane/view-verb` with a real merge commit (shared history, no duplicated
patches), and adds the next view on top, so the branch is self-contained off `land/final5` and
still replays cleanly when `lane/view-verb` lands.

## 2. The recon that paid, and the recon that did not

Priced candidates by runtime, store and exit contract (commands in `LOG`): `reviews.py` 0.05 s /
tracked ledger but folds 1 orphan; `adoption.py` reads the private lake (`.cache/tdt-visibility`,
shared with the live runner — unsafe to corrupt in a probe); `reds.py` runs pytest and refuses a
dirty tree; `escapes.py` 0.4 s warm over the same two tracked ledgers (`evidence/reds.jsonl`,
`evidence/reviews.jsonl`) with exit 0/2 and a deterministic page. `failures` therefore folds
`reds` + `escapes` (the first view after census/walls in design §4), with `escapes.render` as the
byte-identical `--full` and the reds ledger rows as `--json`.

## 3. Decisions, and what decided them

- `--full`/`--map` calls `escapes.render(answer) + "\n"`: `cmp` against `scripts/escapes.py` is
  identical (7056 B, exit 0); `--brief` is `escapes.rate_line` (161 B ≤ 512 B); `--json` is one
  row per reds defect in the window (74 rows, unique ids); the exit code is escapes' (0 measured,
  2 otherwise) in every mode.
- The view callables take a `root: Path = ROOT` (the one `page()` threads through), so a probe can
  point both the tool (`escapes.py --root tmp`) and the view at a temp copy of the ledgers and
  corrupt one without touching the tracked store. `reds.py`'s live-suite half is not run by a
  read verb; the docstring names what `failures` cannot see.

## 4. Dead ends, with their price

- `adoption` (5 orphans) rejected: its lake is `<run_root>/receipts.jsonl` in the shared
  `.cache/tdt-visibility`; corrupting it for a real red-store probe risks the live runner, and it
  has no tracked store path to refuse on.
- `failures --full` cannot be `reds.py`'s page: `reds.py` runs pytest (and exits 2 on a dirty
  tree) unless handed `--from <JUnit>`; the read verb takes no arguments. `escapes` owns the
  ledger-derived page.

## 5. What I could not find

No existing recorded baseline for escapes' page in `census.json`; this lane pins its first
measured size (7056 B) on the view row instead of adding a census baseline the census script does
not derive.

## 6. Where I waited

Nothing waited on a human; the only queue was the 80–128 s pytest subprocess run (each `_run`
spawns a fresh interpreter; ~17 spawns).

## 7. What I would delete, and what I would keep

Keep `scripts/escapes.py` and `scripts/reds.py` until their `--full`/rows equivalence is proven
in a follow-up that includes the live-suite half; the view replaces neither yet.

## 8. Final evidence

- `cmp` of `view failures --full` vs `scripts/escapes.py`: byte-identical, 7051 B clean (7056 B dirty:
  the page prints ` (dirty tree)`), both exit 0.
- Temp-root corrupt-ledger probe (`escapes.py --root tmp` vs `view.main([...], root=tmp)`, both ledgers
  tested separately): tool exit 2, view exit 2 in brief/full/json/map.
- `pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py
  scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q`: 50 passed.
- ruff check/format/pyrefly 0; `check_sizes --changed origin/land/final5`: 4 changed files, 0 over
  budget/ceiling (its own line: cannot split, no claim); `report.py --check`: matches at 8bcef99e2
  (7 rows, 4 re-measured live); `walls-refresh`: 0 of 4 to re-read at 8bcef99e2; audit 60/60, 0 stale.

## 9. What I would tell the next lane, in three lines

`view failures --full` is `escapes.py` byte for byte; `--json` rows are the reds defects in the
window, not the live suite's untracked/regressed reds (run `make reds` for that). The view
callables now receive `root` through `page()`, so the next store-backed view can be probed in a
temp copy with `view.main([...], root=tmp)` against `<tool> --root tmp`. `view-verb` is not on
`land/final5`; this branch merged it, and `scripts/view.py`'s census line count moved to 315.
