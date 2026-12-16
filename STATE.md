# STATE — lane law-log-reds

**Worktree:** `/tmp/wt-llr` · **Branch:** `lane/law-log-reds` from `origin/land/final5` = `314f05206`.
**Brief:** `harness-local/agent-workflow/briefs/law-log-reds.md`.

**Next command:** none — both reds green on the branch; no merge/push (lane ends here).

## What exists

- `docs/harness/LAW-QUEUE.md` §82: pin stays `LANDED @ 9c0ab736f` (the retirement); the rig was at
  the flat scripts root at that sha and moved to the probes role group in `ad3bfc320`. The
  paragraph now names only paths true at the pin and HEAD (`harness/selftest.toml`,
  `scripts/tests/test_engine_ab.py`) and records the move by sha.
- 29 tracked lane logs backfilled in commit `7fe276e8c` (never the linter or either baseline):
  §10 rows for the 28 red logs, `## LOG` blocks for the 22 red logs (opening row `derived` from the
  commit that added the log; command row `none` where no clock is recorded; recorder-gap's exact
  `why: lane start`; crew-docs' existing fence under a `## LOG` heading).
- This lane's log at `evidence/worklogs/lanes/law-log-reds.md`.

## Verified at the final commit

- `make law-check` 0 reds (45 rules; 54 audited = 18 LANDED + 2 UNMERGED + 21 PROSE + 9 dated + 4 terminal).
- `make log-lint` 0 red: §10 48 enforced, LOG 50 enforced (60 logs seen incl. the worktree corpus).
- owning tests 115 passed; `verify-changed BASE=314f05206` green (no python); `static_delta` PASS;
  `check_sizes --changed` vacuous green; `rederive.py` every pin matches; `tip-audit --require-tip`
  65/65 · 0 red · 0 of 4 STALE.
- `verify-docs` exits 2 on 4 pre-existing scrub findings, all byte-identical at the base.
- Census re-derived at the final tree: this lane's worklog is a tip-audit record, so
  `evidence/projection/census.json` tip-audit consumers moved 56/24/3/10/19 → 57/24/3/10/20.
