# lane/surface-prune — work log

Started on `origin/land/final5` (rebased to `b88af8a04`, tip `7d95332c6` + prune-2 land). Recon that paid:
re-probing each top-10 candidate in tracked files, briefs, worklogs, receipts and the explain/provenance
tables. Recon that did not: the study's "0 refs" counts were stale for `check_page_contract`/`gen_font_metrics`
(they had fixture/comment/pin/docstring refs) and for `lake`/`faces`/`reel-loop` (traces or live docs).

Actions (all one commit, pins re-derived at the final commit):
- `scripts/check_page_contract.py` deleted — pinned orphan, 0 recipe/import/test invocations; previously
  deleted in `30b6cbbf4` and re-added in `21a4d1553`; updated the fixture comment, reachable orphan row,
  size budget, stack rule, tier table and census.
- `scripts/gen_font_metrics.py` deleted — pinned orphan, committed metric tables; updated typography's
  living message/comments, reachable orphan row, budget, stack rule, tier table and census.
- `reel-warm`/`reel-serve` folded into `reel` as `REEL_MODE=warm|serve`; docs/README/error text updated.
- `faces` folded into `faces-check` as `FACES_WRITE=1 make faces-check`; gate fix path, docs and selftest
  registration text updated.
- `dead-names` target deleted; script stays live through its two tests, direct command documented in ADR-0077.

Dropped because live: `reel-loop` (docs/style-authoring.md:27 designer workflow, target is the only invoker
of a 1,073-line live script), `reel-tests` (gate pinned by the forbidden-to-edit test_explain_targets.py:180
and the only all-99 reel test runner), `lake` (68 brief / 42 worklog traces, declared alias with its own
legend), `schema-doc` (documented manual generator of `docs/schema.md` in ADR-0004, KNOWN-ISSUES,
onboarding/db-overview; only writer of the generated DDL block).

The one deletion I believe in: `check_page_contract.py`, an orphan whose own history shows it was already
retired once and restored by accident.

Questions/open: the base itself is red in `scripts/tests/test_law_check.py` (§82 pin at `9c0ab736f` predates
the `scripts/probes/` move) and `lint-imports` (`flow` imports `styles`); neither file is in this diff.

Three lines for the next lane: `make faces-check` is the faces gate and `FACES_WRITE=1` rebuilds; bare
`make reel` is offline and `REEL_MODE` picks warm/serve; the deleted scripts' budgets, stack and tier rows
are gone, so do not resurrect them without a new row.

Estimates: 5 target rows removed (109 -> 105) — evidenced; 2 orphan scripts removed (2 -> 0) — evidenced;
wall refresh after the commit is unevidenced until `rederive.py` runs on the committed tree.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T13:32:06-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "scripts/rederive.py", "why": "pins re-derived at the final commit; wall refresh after the commit unevidenced until rederive.py runs on the committed tree"}
```
