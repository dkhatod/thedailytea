# STATE — lane/harness-audit

**Next command:** `make deletions` — remove `mem-map` target, then `who` (+ its 520-line module and
test), updating every doc line that names them, then `make explain`'s provenance fields.

- Census now **60 targets** (was 59; `instruments` added as gate 33) · 0 unclassified.
- **Landed in commit 1:** `scripts/instruments.py` + `make instruments` + nightly step + gate entry;
  `capacity-report` exit 2 `NOT MEASURED` when no row carries `cpu_s`; 78 targeted tests green.
- **Red proven before green:** `make instruments` printed `capacity-report ACCEPTED exit 0` on the
  receipts-without-`cpu_s` fixture; after the fix all 3 probes refuse.
- Verdicts: capacity-report FIX (done) · instruments KEEP+new · mem-map DELETE · who DEMOTE ·
  concepts KEEP (staleness test reads it) · sabotage KEEP (nightly.yml:701 runs it).
- Base for gates: `1084f1eaa`. Never run verify-fast/verify-full (STANDARD-CHANGELOG 14 Dec).

**Last thing that worked:** `uv run pytest scripts/tests/test_instruments.py harness/tests/test_capacity.py
scripts/tests/test_explain.py scripts/tests/test_explain_targets.py -q` → 78 passed.
**Open question:** `reds` and `scorecard` are **not on this branch** (they live at wt-green3
75b570e3d and wt-review cbf33e60f) — the brief's two FIX rows are for their carrier lanes.
