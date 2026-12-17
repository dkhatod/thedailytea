# followups-3 — work log

**Wall clock:** 2026-12-16T11:10:14-05:00 → 2026-12-16T11:15:00-05:00 (5 min)   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 97479997c   **Tip at end:** b49eccc34+   **Files touched:** 5

## LOG

```jsonl
{"t": "2026-12-16T11:10:14-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cat harness-local/agent-workflow/briefs/followups-batch-3.md", "exit": 0, "why": "read the brief"}
{"t": null, "stamp": "none", "cmd": "git worktree add -b lane/followups-3 /tmp/wt-fu3 origin/land/final5", "exit": 0, "why": "own worktree off the fetched base"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=followups-3", "exit": 0, "why": "open the log and sidecar"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_config_explain.py -q -k test_the_printed_env_names_are_the_ones_settings_reads", "exit": 1, "why": "red-before with wrong _env_names returning TDT_ prefix"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_size_debt_reasons.py -q", "exit": 1, "why": "red-before with fake evidence/projection/fake_renamed_census.py key"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_trial_report.py scripts/tests/test_config_explain.py scripts/tests/test_check_sizes_guard.py scripts/tests/test_size_debt_reasons.py -q", "exit": 0, "why": "owning tests green: 36 passed, 1 skipped"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q", "exit": 0, "why": "parity trio 76 passed"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check .", "exit": 0, "why": "lint 0"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format --check .", "exit": 0, "why": "format 0"}
{"t": null, "stamp": "none", "cmd": "uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes 'frontend/scripts/**'", "exit": 0, "why": "types 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed origin/land/final5", "exit": 0, "why": "0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census re-derived: trial_report lines 694->692, tip-audit consumer 45->47"}
```

## 1. Where I started, and why there

Read the batch-3 brief, fetched `origin/land/final5` (`97479997c`), created `/tmp/wt-fu3` from it. The
premise held: `trial_report.TOOLS` had 48 rows / 51 prefixes with `view` and `escapes` listed twice
(46 rows / 49 prefixes after dedupe); `config_explain._env_names` was the single owner of printed env
names; `size_debt_reasons.json` held one key (`evidence/projection/census.py`, 929/700).

## 2. The recon that paid, and the recon that did not

- `wc -l scripts/tests/test_check_sizes_guard.py` → 98: the file was exactly at its recorded budget,
  so adding the guard there failed `check_sizes --changed` (109/98). The brief allowed a sibling;
  moved the guard to `scripts/tests/test_size_debt_reasons.py` (22 lines, under the 50-line floor).
- `ruff check .` flagged S108 on a hardcoded `/tmp/...` value in the env loop; derived it from
  `tmp_path` instead.
- `check_sizes --changed land/final5` uses the stale local branch (`45e0668f2`); used the fetched base
  `origin/land/final5` (`97479997c`) the lane actually started from.

## 3. Decisions, and what decided them

- Dedupe kept the first `view`/`escapes` rows; `classify` takes the first match, so order is unchanged.
- The env test derives each field's moved value from the field annotation/metadata plus a small
  explicit map for constrained validators (timezone, literals, URL/path fields), and clears every
  printed and `TDT_<FIELD>` name before taking the baseline. Loops 30 fields, 0 skipped.
- Stale-reason guard reads the tree only through `check_sizes.tracked_files()` so scope and ceilings
  keep one owner.

## 4. Dead ends, with their price

- Adding the guard to `test_check_sizes_guard.py` cost one edit + one `check_sizes` run (~1 min); the
  ratchet caught it before commit.

## 5. What I could not find

Nothing blocking; no field without an env name, so the skip path is only future-proofing.

## 6. Where I waited

No waits.

## 7. What I would delete, and what I would keep

Keep the sibling test file: it makes the 98-line budget honest instead of compressing a test.

## 8. What I would tell the next lane, in three lines

Run `check_sizes --changed origin/land/final5` before adding to a file at 100 % of budget.
A guard that proves a key is live is one `tracked_files()` set difference.
Loop the model, never a copied count.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
