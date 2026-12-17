# blind-selection-edges-pass2 — work log

**Wall clock:** 2026-12-16T19:00-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** c03c72fec   **Tip at end:** see `git log -1`   **Files touched:** 12

## LOG

```jsonl
{"t": "~19:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_blind_inventory.py (new deletion + malformed tests) -q", "exit": 1, "why": "red-first: both new guards failed before the data-edge fix"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_blind_inventory.py -q", "exit": 0, "why": "14 passed after diff-filter ACMRD, row audit and validator"}
{"t": null, "stamp": "none", "cmd": "sabotage.py --only blind-inventory-* (4 entries)", "exit": 0, "why": "4/4 bit; coverage 47/47 guards with a mutation"}
```

## 1. Where I started, and why there

The blind review listed 4 blockers and 5 followups on `lane/blind-selection-edges` at c03c72fec: the
20 declared-edge rows omitted real readers, `changed_data()` filtered deletions out, the pin was prose,
`test_blind_inventory.py` was invisible to sabotage discovery, malformed rows vanished, and the merge
onto 0aab0be8e conflicted. I read the review JSON first; every claim reproduced with the stated probe.

## 2. The recon that paid, and the recon that did not

- Paid: `git grep -l` over tests for each declared glob's basename plus the global scanners
  (`test_primitive_duplication.py`, `test_named_paths.py`, `test_script_cli_imports.py`) found the
  four named omissions and showed the same omission existed on every scripts/*.py row.
- Paid: running the review's four probes in detached coworktrees before editing gave the exact
  before/after plan lines (setup 1 test, versions 6, env 5, census DOC_ONLY exit 0).
- Cost: the first row-audit edit tripped a line-quote repair in `harness.toml` and had to be fixed
  with a TOML parse before any test could run (~2 min).

## 3. Decisions, and what decided them

- **Global scanners are readers too.** `test_primitive_duplication.py` AST-counts raw spawns in every
  python file and `test_named_paths.py` parses every non-test python file in the five trees;
  `test_script_cli_imports.py` probes every top-level `scripts/*.py`. Putting them on the rows they
  scan closes the class instead of only the two files the reviewer probed.
- **Deletion is part of the data-edge diff.** `--diff-filter=ACMRD` keeps a deleted declared file
  selecting its declared tests; a docs-only diff is still DOC_ONLY.
- **Malformed rows get a shape validator beside the lenient reader.** `data_edge_problems()` reads
  the same TOML and names non-table rows, missing/non-string glob, non-list/non-string tests, and a
  non-string why; `declared_edge_problems` prepends it.
- **The ceiling is a constant in the guard, not just the JSON.** `BLIND_PINNED = 18` makes a reason
  row plus `pinned 18→19` red; lowering debt lowers both in the same commit.
- **`test_blind_inventory.py` joins `GUARD_GLOBS` plus 4 mutations and a pin of 10.** Moving the
  constant into `sabotage_catalogue_gates.py` keeps `sabotage_catalogue.py` at its 262-line budget.

## 4. Dead ends, with their price

- Adding the third glob to `GUARD_GLOBS` in `sabotage_catalogue.py` added a line over its recorded
  262-line budget; ruff also refuses two elements per line in a multi-line tuple. Moved the
  constant beside the new gate rows and re-exported it (~5 min).
- `census.json` went stale twice: once from the new rows/validator, again after the merge commit
  because the newly tracked `verify_selection.py` moved scenarios 126→127. Final rederive at the
  tip is the only answer (`scripts/rederive.py`).

## 5. What I could not find

- No test reads the whole repo's python for import-time crashes except `test_script_cli_imports.py`
  (scripts only); a future harness-wide sweep would be a new reader to add to every row.

## 6. Where I waited

- Merge onto origin/land/final5 touched `STATE.md`, `docs/projection-layer-design.md`,
  `evidence/projection/census.json`, `harness/report/report.{md,html}` and `scripts/tip_stamps.json`;
  resolved by re-deriving census/report and refreshing stale walls at the clean tip.

## 7. What I would delete, and what I would keep

- Delete: the `"why"` non-string coercion in `data_edges()` — now reported by `data_edge_problems`.
- Keep: `test_blind_inventory.py` as the single owner of both the blind predicate and the pin.

## 8. What I would tell the next lane, in three lines

- Run the four review probes before trusting the row list; `verify_changed --plan` is the judge.
- A row's tests must include every global AST/import scanner that parses the file.
- After merging land/final5, commit once, then run `scripts/rederive.py` on the clean tree for
  report and wall stamps, then `make tip-audit ARGS=--require-tip`.

## 9. Honest numbers

- Saved: one full `verify-fast` versus declared selection (evidenced by the plan outputs).
- Lost: ~5 min on the `GUARD_GLOBS` size/format detour (unevidenced).

## 10. Tools I did not use, and why

- `make cost` — not_used (lane receipt not needed for this scoped fix).
- `make find` — not_used (the review named the files).
- `make measure` — not_used (no timing claim depends on it).
- `make owns` — not_used (subject was explicit: declared edges).
- `make explain` — not_used (the review and brief named every path).
- `make verdict` — not_run (no lane verdict claim requested; tip-audit covers the tree).
- `make lanes` — not_used (one named continuation lane).
