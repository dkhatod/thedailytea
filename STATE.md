# STATE — lane/harness-audit

**Next command:** commit, then `make concepts ARGS=--write` (the ledger measures HEAD, so the new
test file must be committed first), then `evidence/audit/TARGETS.md` + worklog.

- **Census 59 → 58** (was 59 at base; +1 `instruments`, −2 retired). Gates 32 → 33, non-gate 35 → 33,
  0 unclassified throughout.
- **Commit 1:** `make instruments` + `capacity-report` NOT MEASURED/exit 2 + nightly + gate 33.
- **Commit 2 (this one):** `who` and `mem-map` retired with one-line replacements in the Makefile;
  `scripts/who.py` (519) + `scripts/tests/test_who.py` deleted; `make explain` gains
  `record`/`readers`/`invoker` per target and prints `DELETION QUEUE (18)`.
- **Gates caught two orphans I would have missed:** `check_doc_freshness` (docs/README.md
  `governs: scripts/who.py`) and `make concepts` staleness (docs/concepts.md).
- Known reds to attribute: `test_verdict_end_to_end` ×3, `test_verify_shard` ×1 — check against
  `1084f1eaa` before claiming they are not mine.

**Last thing that worked:** `uv run pytest scripts/tests harness/tests/test_capacity.py -q` →
826 passed, 5 failed (the four above plus the concepts ledger, fixed by regenerating it).
**Open question:** none blocking. `reds`/`scorecard` FIX rows belong to their carrier branches.
