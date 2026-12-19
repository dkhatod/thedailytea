# landing-obligation-ledger-1 — work log

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin land/final5; git rev-parse origin/land/final5", "exit": 0, "why": "floor 746ebe584"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/landing-obligation-ledger-1 /tmp/wt-lol1 origin/land/final5", "exit": 0, "why": "lane-start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py (whole tree, base)", "exit": 1, "why": "measure the orphaned comment-pins gate: scripts +359, harness +38, evidence +24, other +7"}
{"t": null, "stamp": "none", "cmd": "uv run python -c 'import explain_gates; ...' (catalogue gates whose when claims landing)", "exit": 0, "why": "found 3: ci-vulture-triage, ci-land-check, ci-land-suite"}
{"t": null, "stamp": "none", "cmd": "uv run python - (scripts.toml role=gate scripts executed by verify/nightly after make expansion)", "exit": 0, "why": "found 7: land_check, run_drills, flake_hunt, instruments, sabotage, test_value, vulture_ratchet"}
{"t": null, "stamp": "none", "cmd": "uv run python -c 'import land_obligations; meta_gate_problems(load())'", "exit": 0, "why": "measured base orphan count before seeding: 16 landing-owned gates are tools, 3 catalogue landing gates real"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_landing_obligations.py -q (red-first)", "exit": 1, "why": "module absent on base: ImportError red; then 16 passed / 1 failed on the wiring before the fake-git fix"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_landing_obligations.py -q", "exit": 0, "why": "31 passed after wiring"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/scripts_inventory.py --write; --gate", "exit": 0, "why": "211 top-level scripts, ceiling 210 to 211 with a [[raise]] row"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 746ebe584", "exit": 0, "why": "land_check 698/700, land_obligations 667/700, 0 over budget"}
```

**Wall clock:** unobserved start -> 2026-12-19T07:45Z   **Commands:** ~45   **Guarded seconds:** unknown
**Tip at start:** 746ebe584   **Tip at end:** 2a98aee9b (pre-worklog commit; final sha in the report)   **Files touched:** 11 code/docs + 8 derived

## 1. Where I started, and why there

The brief, `docs/harness/HEAD.md`, `harness-local/agent-workflow/SELF-IMPROVE.md` rot #20 (and
#12/#16-#19), `scripts/land_check.py` (7 stages + suite + precheck mode), `scripts/land_precheck.py`
(7 stages), `scripts/land_rows.py`, `scripts/skip_guard.py`, `scripts/land_suite_config.py`,
`scripts/tip_audit.py`'s `suite_green`, `harness/scripts.toml`, `harness/selftest.toml`,
`.github/workflows/{verify,nightly}.yml`, `scripts/explain_gates.py`, `docs/harness/LANDING.md`.
Baseline: the land_check/land_suite/precheck tests; the 700-line ceiling on `scripts/land_check.py`
at 688 and `scripts/land_train.py` at 677/677.

## 2. The recon that paid, and the recon that did not

- **Paid:** measuring the candidate invoker sets before choosing the meta-gate's rule. `owner =
  "landing"` in `harness/scripts.toml` selects 16 gates of which 7 are tools no landing path runs
  (`land_gate`, `land_train`, `quick`, `verify_commit`, `verify_stages`, `verify_tally`,
  `import_contracts`) — too broad to mean "claims to gate landing". The catalogue's `when` text
  claiming landing (`land-check|land-suite|landing|\bat land time\b`) selects exactly 3 gates
  (`ci-vulture-triage`, `ci-land-check`, `ci-land-suite`), and expanding the two workflow files
  through the Makefile selects 7 gate scripts; those are the two orphan rules the meta-gate owns.
- **Paid:** measuring whole-tree `check_comments.py` at the base (exit 1: scripts 4347 vs pin 3988,
  harness 2426 vs 2388, evidence 38 vs 14, other 477 vs 470) before deciding its invoker. Making it
  an 8th `land-check` stage would have made the floor permanently red on this tree and cost every
  lane; it is a named `lander:comment-pins` obligation instead, UNKNOWN on every receipt with the
  sentence naming the tree, and `land-check` keeps its 7 stages (precheck its 7).
- **Paid:** the budget measurement: `land_check.py` was 688/700, so `_summary` + `OBSERVER_NOISE`
  moved to `land_rows.py` (the module that already reads the floor's observations), leaving
  `land_check.py` at 698/700 after the wiring.
- **Bought nothing:** a first pass requiring every `role = "gate"` landing-owned script to have an
  invoker (would have demanded 7 tool rows and turned the meta-gate red on the base tree), and a
  first pass matching `land` as a substring in catalogue text (hit `law-check`'s "LANDED sha"
  and `bombadil-sources`'s `land/final5` branch).
- **Bought nothing:** parsing the Makefile with a regex that skipped lines starting with `.` broke
  when a heredoc edit dropped one backslash in `\s*` — `instruments`/`drills` read as missing
  targets until the meta-gate printed the two names; the fix is the one-line regex, not a second
  parser (the tree already has `reachable_graph.makefile_recipes`; this module keeps its own six-line
  reader because it needs only recipe text, not edges).

## 3. What I could not find (and what I did not run)

- **`corpus-quality-gate-1`'s `corpus_skipped` work is not on this base** (`git grep
  corpus_skipped` empty at 746ebe584): this lane's corpus obligation reads the observed run's
  `test_results` skip reasons itself (`land_rows.skipped_reasons`) and matches the row's
  `skip_markers`; when that lane lands, the marker list is the join point.
- **`pr-base-floor-compare-1` / `land_floor.py` are not on this base** either, so rot #19's
  comparison base has no obligation row here.
- **`make land-suite` was not run in the lane** (602.2 s was the floor's own receipt; the whole
  suite is the lander's receipt job and `verify-fast`/`verify-full` are forbidden in a lane): the
  new receipt fields are proven by the fake-observed-run tests, not by a 10-minute suite.
- **No `timeout` binary on this machine** (`/bin/bash: timeout: command not found`): commands
  were kept short instead.

## 4. Where I waited

- `fabric_exec`'s 120 s tool timeout killed one combined pytest run (`test_land_check*` +
  `test_land_precheck.py` + `test_land_suite_*`); split into the fast files, then the precheck file
  alone.

## 5. The one deletion I believe in

`scripts/land_check.py::_summary` and `OBSERVER_NOISE` (25 lines) had no caller outside
`land_check`; moving them to `land_rows.py` (which already re-exports the floor's observation
readers) is what bought the 22 lines the obligations wiring needed under the 700-line ceiling.

## 6. Three lines for the next lane

1. Add a ledger row before adding a landing gate: `meta_gate_problems` will not let an unlabelled
   catalogue landing gate or CI-run gate script through, and the row's `gate` must resolve.
2. A new `land-check` stage must be added to `land_check.CHECK_STAGES` (the ledger invokers and
   `test_land_check.py`'s 7-name list both pin it; expect to update both deliberately).
3. `make land-suite` on the landed tree will re-write `evidence/suite_green.json` with
   `obligations` and `hermeticity`; the committed receipt at 746ebe584 has neither and `tip-audit`'s
   `suite_green` will refuse it until that run.

## 7-9. HONEST NUMBERS / LIMITS

**Provenance note:** the LOG block has no clock anchor before 2026-12-19T07:45:02Z; the lane started
earlier, untimed, and no minute is invented for it.

- 23 seeded rows: **evidenced** (`uv run python -c 'import land_obligations; print(len(load().obligations))'`
  -> 23).
- 0 meta-gate problems on the seeded ledger, and a fake orphan catalogue gate / fake workflow gate
  script / ghost invoker / unresolvable gate each red by name: **evidenced**
  (`scripts/tests/test_landing_obligations.py`, 17 passed in 0.77 s).
- 1 blocking obligation makes the receipt not green and `run_suite` exit 2 with no receipt file:
  **evidenced** (`test_a_skipped_required_corpus_obligation_makes_the_receipt_not_green`,
  `test_run_suite_refuses_to_write_a_receipt_when_an_obligation_blocks`).
- Whole-tree `check_comments` is red at the base (+359/+38/+24/+7): **evidenced** (command above);
  recorded UNKNOWN, not fixed by this lane.
- Seconds saved by refusing an UNKNOWN receipt: **unevidenced** (no red landing to time).
- Rework proof: reverting `scripts/land_check.py` to 746ebe584 reds **15 of 17** tests in
  `test_landing_obligations.py` (0.69 s); disabling the catalogue-orphan branch reds
  `test_meta_gate_reds_a_fake_orphan_catalogue_gate`; disabling the workflow-script orphan branch
  reds `test_meta_gate_reds_a_fake_workflow_gate_script_and_accepts_a_covered_one`; restored tree
  17 passed in 0.89 s: **evidenced**.
- Lines checked at the lane tip: `verify-changed --base 746ebe584` **green** 33 test files, 396
  passed / 0 failed / 1 skipped, static 17.2 s + tests 430.4 s = **451.1 s**; `check_sizes --changed
  746ebe584` 8 changed files, **0 over budget** (land_check 698/700, land_obligations 667/700);
  `static_delta --base 746ebe584` **PASS** (0 introduced after the pyrefly fix in 4c6fb15cc);
  `context_map --check` green; `check_comments --changed 746ebe584` 0 unmarked added;
  `harness.py check --fail-on-seam --base 746ebe584` exit 0 (doc change, no seam touch);
  `worklog_lint` 0 red; `rederive` fixed point; `tip_stamps --signal` 4 walls current;
  `tip_audit --require-tip` **96/97** with 0 of 4 walls stale, 0 of 4 bad, the one red being the
  suite receipt (stale at f3dab3b70 and written before the obligations block existed — the lander's
  `make land-suite` at the landed tree): **evidenced** (commands in the report).
- Not run: `make land-suite` (602.2 s floor receipt), `make verify-fast` / `make verify-full`
  (forbidden in a lane), `make instruments`, `make sabotage` outside `rederive` (run inside
  rederive: **74/74 guards bit** green at 3b8a184f5).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (git grep and rg on known file lists)
- make explain — not_used (gates were not failing; owning tests are direct)
- make cost — not_used (no run above ~10 s; the suite was not started)
- make verdict — not_used (changed tests were run directly; no unrelated red met)
- make lanes CLAIM — not_used (single-lane worktree, no overlapping edit seen)
- make lane-start — not_present (not invoked; worklog written at the end from the LOG block)
