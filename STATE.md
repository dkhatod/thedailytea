# STATE — lane/upkeep

**Last command that worked:** `uv run python scripts/upkeep.py --top 6` (~2.0 s; page with formula,
decomposition, orphans/audit candidates). `--json` dumps the same page.

**Last command that worked:** `scripts/tests/test_upkeep.py` 15 passed; `make explain` 0 unclassified;
`static_delta --base 1084f1eaa` PASS; `check_sizes --changed 1084f1eaa` 0 over.

**Next command:** the proof set (timing, `--json` via `python3 -c`, `--since 1 day`, red proof), then the work log and report.

**Open questions**
- Contact is `unknown` for every module on this clone's lake: `run_blobs` has 0 rows and both ok
  coverage runs are vitest. Proven orphans therefore cannot exist here; the page prints
  `AUDIT FIRST` (no owner + no importer, contact unknown) with last-touch dates instead.
- fan-in comes from `scripts/concepts.py` (importers per tracked text), not from the impact gate,
  whose graph is not on this base. `.svelte/.ts/Makefile` have no importer edge -> `NOT M`.
- Fill uses the design ceiling (700/1900), not `size_budgets.json`: 1 387 of 1 526 modules were
  recorded at budget == lines, so the ratchet leaves 0 headroom by construction. The ratchet is
  printed as `*` when it pins the file.

**Commits after this one:** Makefile target + `make explain` classification, tests, docs, report.
