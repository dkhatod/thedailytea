# STATE — lane law-log-reds

**Worktree:** `/tmp/wt-llr` · **Branch:** `lane/law-log-reds` from `origin/land/final5` = `314f05206`.
**Brief:** `harness-local/agent-workflow/briefs/law-log-reds.md`.

**Next command:** run `make log-lint` after backfilling the 29 tracked lane logs, then
`make verify-changed BASE=314f05206`, `make rederive`, `make tip-audit ARGS=--require-tip`.

## What exists

- `docs/harness/LAW-QUEUE.md` §82: the pin is `LANDED @ 9c0ab736f`, where the rig was
  `scripts/engine_ab.py` (the probes move landed at `ad3bfc320`, after the pin). The paragraph now
  names paths true at both the pin and HEAD (`harness/selftest.toml`,
  `scripts/tests/test_engine_ab.py`) and records the later move by sha.

## Open

- `make log-lint` pre-existing reds: 28 §10 + 22 LOG over tracked logs (brief expected 26/21).
- The rule is right; the data (29 logs missing blocks) is wrong. Backfill honestly with `derived`
  opening rows (first commit) and `none` rows for untimed commands; no baseline edits.
