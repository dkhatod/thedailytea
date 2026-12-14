# STATE — lane/harness-audit (final)

**Done.** Census **59 → 58**, 0 unclassified, `DELETION QUEUE (18)` printed, `make instruments` green.

- `evidence/audit/TARGETS.md` — the 58-row table (KEEP 56 · FIX 2 · DEMOTE 2 · DELETE 0).
- `evidence/worklogs/lanes/harness-audit.md` — the path, the three wrong brief premises, the prices.
- Mechanisms: `make explain` per-target `record`/`readers`/`invoker` + deletion queue;
  `make instruments` (3 probes, red proven before green).
- Retired: `who` (module 520 + test 519 + docs), `mem-map` (target only; module stays for `cost.py`).
- Fixes: `capacity-report` exit 2 `NOT MEASURED`; `explain_gates.py` split (948 → 914).
- Verified: `static_delta --base 1084f1eaa` PASS · `check_sizes --changed` 0 over budget ·
  `scripts/tests` + capacity + verification-workflow 867 passed / 3 failed (all 3 reproduce at base).

**Next command (for the next lane):** `make instruments`, then read the 18 names in `make explain`'s
last line and name a reader or an invoker for each — or write the one-line replacement.
**Open question:** `reds`/`scorecard` FIX rows belong to `lane/green-base` `75b570e3d` and
`lane/scorecard` `cbf33e60f`; they are not targets in this tree.
