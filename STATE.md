# STATE — lane extraction-probes-1-pass4 (re-merge pass1–pass3 onto the moved final5 tip, keeping final5's provenance/census architecture)

Base = `lane/extraction-probes-1-pass3` @ `13a35a6d1` merged with `origin/land/final5` @ `682f0295c`
(merge commit `be387748a`; resolved to final5's `scripts/explain_provenance_rows.py`,
`evidence/projection/census_classes_different.py` and `scripts/size_pins.py`; deleted the obsolete
lane-side `scripts/explain_provenance_rows.json`; source overlaps resolved and derived pins
re-derived at the final commit). Worktree `/tmp/wt-ep1p4`; branch
`lane/extraction-probes-1-pass4`; worklogs `evidence/worklogs/lanes/extraction-probes-1.md`,
`-pass2.md`, `-pass3.md`, `-pass4.md`; raw data
`/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/studies/data/extraction-probes-1/`;
study `records/studies/extraction-probes-1-2026-12-17.md`; ledger
`records/studies/library-decisions-2026-12-17.md`. No merge, no push; commit on the branch;
land-suite/verify-fast/verify-full never run.

## Decisions
- **Architecture kept from final5:** `scripts/explain_provenance.py` is the public door over
  `scripts/explain_provenance_rows.py` (rows as Python data), with
  `evidence/projection/census_classes_different.py` and `scripts/size_pins.py`; the lane's
  rows-JSON split is gone. `STATE.md` and `docs/projection-layer-design.md` point the tip-audit
  provenance row at `scripts/explain_provenance_rows.py:592` (the current tip-audit row).
- **Source overlaps:** `backend/tests/test_ingest_accounting.py` and
  `backend/tests/test_telemetry_source.py` take final5's wider rewrites;
  `scripts/sabotage_catalogue_gates.py` takes final5's 55-guard catalogue (card-currency targets
  `scripts/explain_provenance_rows.py`); `scripts/tests/pyrefly_suppressions.toml` takes
  final5's census_classes.py suppression; `scripts/size_budgets.json` and its pin test reconcile
  with `scripts/size_pins.py` at the merged tree.
- **Substantive pass1–pass3 work kept:** `HOST_CONCURRENCY = 16`, `SHORTS_CONCURRENCY = 16`
  (ADR-0091 am. 03), the burst/rate guard `test_the_burst_and_rate_politeness_constants_stay_put`,
  the one-wave Shorts test, `docs/plugins.md` budget line; `yt_app_probe.json` stores the
  per-video `is_short_by_id` map (15/15); study/ledger corrections cite `srcset_probe3.json`
  rows, selectolax article_blocks p50 22.8 ms + off-loop parse, and the 25/25 Substack slug lists
  in `substack_probe2.json`.
- **Citation hygiene:** no backticked `path:NNN` past the end of a file; `check_doc_citations.py`
  exits 0; census, reachable, EXPECTED, report and wall stamps re-derived at the final commit.

## Proof at the final commit (tree clean)
- **Citations:** `scripts/check_doc_citations.py` exit 0; `scripts/tests/test_check_doc_citations.py`
  14 passed; `scripts/sabotage.py --only doc-citation-symbol` BITE.
- **Census/sizes:** `scripts/tests/test_projection_census.py` 10 passed;
  `scripts/tests/test_check_sizes_write_tree.py` 1 passed; `scripts/size_pins.py --check` green;
  `rederive.py` exit 0, every pin matches, 0/4 walls to re-read.
- **Owning tests:** fetch budget (6) + YouTube (5) + parity; sizes; static delta; seam.
- **tip-audit --require-tip:** 69/70 (the one red is the lander's suite receipt), 0/4 stale;
  `log-lint` own green.

## Next command
Nothing pending: lane at its final commit; re-review and landing are the manager's (`make land-suite`
is the lander's).
