# escape-at-landing-pass2 — work log

**Wall clock:** 2026-12-17T00:35-05:00 (first brief read) → 2026-12-17T01:28-05:00 (~53 min)   **Commands:** 14   **Guarded seconds:** 324 (verify-changed 323.2 s + static 9.3 s; rederive walls 283.9 s)
**Tip at start:** 78da8f061 (`lane/escape-at-landing`)   **Tip at end:** 4d1941121   **Files touched:** 12

## LOG

```jsonl
{"t": "2026-12-17T01:27:45-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/escape-at-landing-pass2 /tmp/wt-eal2 lane/escape-at-landing", "exit": 0, "why": "worktree off the lane base 78da8f061 (not in origin/land/final5)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py -q", "exit": 0, "why": "baseline 23 passed before edits"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/eal2probe/probe.py", "exit": 0, "why": "real-observer probe proved run_suite(root, base=base) records selection_runs at head sha and escape_report scores 1/1 red / 0 pairs green"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py -q", "exit": 1, "why": "red-first: 3 red (receipt xfail/tests keys, xfail skipped split, --json missing --from prose before JSON)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_escape_rate.py -q", "exit": 0, "why": "25 passed after fixes 2-4; e2e base= test passed on the current tree, mutation proof pending"}
{"t": null, "stamp": "none", "cmd": "mutation proof: drop the if base: record_selection call in run_suite", "exit": 1, "why": "both parametrized e2e cases red (no selection line, no selection_runs row)"}
{"t": null, "stamp": "none", "cmd": "mutation proof: disable the git_snapshots sha/dirty guard", "exit": 1, "why": "bad-row loop red: other-sha row writes a receipt and exits 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 78da8f061", "exit": 1, "why": "4 files grew past budget (escape_rate 149/148, land_check 665/641, test_escape_rate 313/294); split, not compress"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 96, EXPECTED 175->176, reachable live 309->310; walls sabotage 47/47 BITE + parameter-proofs 18/18 at 8ee7f88e8"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=78da8f061", "exit": 2, "why": "first run: 177 passed / 1 failed (test_projection_census: escape_rate 148->147, land_check 641->611 in projection doc §3)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 78da8f061", "exit": 0, "why": "no seam touches"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=78da8f061", "exit": 0, "why": "green: 178 passed / 1 skipped / 0 failed, 13 of 827 test files, static 9.3 s + tests 310.8 s = 323.2 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "70/71 at 4d1941121: the 1 red is the suite receipt (the lander's, never run land-suite in a lane)"}
```

## 1. Where I started, and why there

Read `docs/harness/HEAD.md`, then the brief, then
`harness-local/agent-workflow/reviews/escape-at-landing.json` (0 blockers, 5 followups). Verified
`78da8f061` was not an ancestor of `origin/land/final5`, so the worktree was cut from
`lane/escape-at-landing` as the brief said. Read the consumer code first:
`scripts/land_check.py::run_suite/run_row/record_selection`, `scripts/escape_rate.py::main`,
`harness/bin/tdt_test_visibility/impact_numbers.py::escape_report`, `schema.py` (`runs` has
`xfail`, `git_snapshots` PK `run_id`), and the three tests that pin the receipt keys.

**One brief premise needed a correction, not a stop:** the review names
`docs/testing-visibility.md §4` for the receipt-count sentence, but the receipt key list is owned
by `docs/harness/HOWTO-tooling.md` (the §4 page only describes the landing/selection join). The
rule was stated in both: HOWTO-tooling owns the shape, §4 got one sentence on the counts and the
clean-snapshot refusal.

## 2. The recon that paid, and the recon that did not

- Paid: a 30-line probe (`/tmp/eal2probe/probe.py`) against a temp git repo and temp
  `VISIBILITY_HOME` proved the whole real-observer loop before writing the test: selection
  `mode=fallback` with 0 nodeids (the failing test is unchanged at base, so it is not selected),
  truth run green judged `0`, truth run red scored `pairs=1 escaped=1`. It also exposed that a
  probe script living in `/tmp` shadows stdlib `struct` — moved it to `/tmp/eal2probe/`.
- Paid: reading `scripts/check_sizes.py`'s docstring rule 1 ("No growth") before editing; it is
  why the two splits below are responsibilities, not line squeezing.
- Did not pay: `make lane-start LANE=...` — the recipe hung behind `KIT_GUARD` for 120 s and was
  killed; `uv run python scripts/evidence.py --lane-start escape-at-landing-pass2` directly
  answered in <2 s. The worklog header says `Tip at start: 4d1941121` because lane-start ran at
  the end; the real start was `78da8f061`.

## 3. Decisions, and what decided them

- **Followup 1 test uses the real observer, not a fake one.** It creates a temp repo whose base
  commit holds the probe test and whose HEAD changes `a.py` only, then calls
  `land_check.run_suite(root=root, base=base)` with a fresh temp lake. That exercises
  `record_selection` + `observe run land-suite` + the real `selection_runs`/`runs`/`git_snapshots`
  rows + `escape_report` in one path; a fake observe would only prove our fake wrote rows.
- **Followup 2 gated the exit-0 prose; refusal prose (exit 2) stays prose.** `_parse` does not
  yet know `as_json` when it rejects `--last 0`, and usage refusals are not data. The four
  data paths (no lake, empty lake, unjudged selection, missing `--from`) are asserted through
  `json.loads`.
- **Followup 3: `skipped` stays xfail-free, receipt adds `xfail` + `tests`.** `summary.py` sets
  `counts["skipped"] = report.skipped - report.xfail`, so the run row keeps them apart; the
  receipt now mirrors that and `tests` is the run row's counted outcomes
  (`passed + failed + skipped + xfail`), matching the junit `tests=4` the review observed.
- **Followup 4: `run_row` joins `git_snapshots` (LEFT JOIN); missing row → `None` → exit 2.**
  `run_suite` compares `sha` to `head_sha(root)` and requires `dirty is False` before writing a
  receipt, so a missing, dirty or other-sha snapshot never certifies.
- **Splits forced by size budgets, and genuinely right:** `scripts/land_rows.py` owns the
  truth-run reads (`run_row`, `published_run_id`) so `land_check.py` stays the floor's sequence
  and receipt shape (641→611 lines); `scripts/tests/test_escape_rate_json.py` owns `--json`
  output discipline (test_escape_rate stays 294); `escape_rate.py` uses one conditional print
  (148→147). No ceiling or budget was raised; no code squeezed.

## 4. Dead ends, with their price

- `make lane-start` behind memguard: 120 s lost, killed; direct `scripts/evidence.py --lane-start`
  worked. (Target is not broken; the guarded wrapper waited.)
- Running the probe from `/tmp/probe_eal2.py`: Python imported `/tmp/struct.py` (a repo script)
  as stdlib `struct` and crashed duckdb import — ~1 min to diagnose and move the file.
- First `static_delta`: E501 + pyrefly missing-import from the new import in the test — 2
  minutes; fixed in the same pass as the split.

## 5. What I could not find

- No consumer reads the new receipt keys yet: `tip_audit.py::suite_green` reads only
  `digest`, `sha`, `passed`, `failed`; `view.py` calls `tip_audit.suite_green`; no other reader
  of `evidence/suite_green.json` exists outside that check, the workflow upload path and the
  docs. The old committed receipt has no `xfail`/`tests` and stays stale by design (the lander
  regenerates it; never `make land-suite` in a lane).
- The escaped-failure e2e uses an empty selection (0 nodeids) because a cold temp lake has no
  universe; a test where the selection contains other tests and still misses the failing one
  would need seeded coverage rows. The `1/1` score is what the review's finding asserted.

## 6. Where I waited

- `make verify-changed BASE=78da8f061`: 323.2 s twice (first red on projection doc lines, then
  green); `rederive.py` walls: sabotage 139.5 s + parameter-proofs 118.3 s.
- Nothing else waited; every test run was <15 s.

## 7. What I would delete, and what I would keep

- Delete: nothing new this lane. Keep the split `scripts/land_rows.py` — it is the boundary
  between "run the suite" and "read the observer's record", and it is where the next receipt
  key lands.
- Keep the real-observer e2e test; an end-to-end test with a fake observer would have missed
  the mutant that started this lane.

## 8. What I would tell the next lane, in three lines

- `check_sizes --changed` budgets are per-file and "no growth": if a case grows a test past
  budget, move a coherent group of tests to a new file and re-run `rederive.py` (EXPECTED,
  reachable, census) plus the projection §3 line counts.
- Running the real observer in a temp repo needs `.gitignore` for `__pycache__/` and
  `.pytest_cache/` or `dirty()` reds the truth run; a test file unchanged at base is not
  selected, so it can escape.
- The lander still owes the fresh `make land-suite BASE=<tip>` receipt (the 1 tip-audit red) and
  the rebase onto the landing tip (followup 5, out of scope).

## 10. Tools I did not use, and why

- `make find` — not_used (the brief and review named every file; `grep` over `scripts/` was faster)
- `make explain` — not_used (read `check_sizes.py` and `land_check.py` docstrings directly)
- `make cost` — not_used (no command risked memory: owning tests <15 s, verify-changed 323 s)
- `make verdict` — not_used (the lane's own tests plus `verify-changed` answered; `make reds` not asked)
- `make lanes` — not_used (worktree `/tmp/wt-eal2`; no shared-file coordination needed)
