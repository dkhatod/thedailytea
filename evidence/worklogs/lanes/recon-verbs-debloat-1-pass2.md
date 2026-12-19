# recon-verbs-debloat-1-pass2 — work log

**Wall clock:** 2026-12-18T23:45Z session (19 Dec UTC)   **Tip at start:** `5c9380315`   **Tip at end:** `git log -1`
**Files touched:** see `git diff --stat 8b4a44baa`

## LOG

```jsonl
{"t": "~23:50Z", "stamp": "observed", "cmd": "git coworktree add -b lane/recon-verbs-debloat-1-pass2 /tmp/wt-rvd1p2 lane/recon-verbs-debloat-1", "exit": 0, "why": "lane start"}
{"t": "~00:00Z", "stamp": "derived", "cmd": "VISIBILITY_HOME=evidence/adoption-sample make adoption ADOPTION_ARGS='--since 2026-12-15T00:00:00Z --until 2026-12-16T23:59:59Z'", "exit": 0, "why": "blocker closed: README recipe now exits 0 (retired make lake exited 2)"}
{"t": "~00:05Z", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_adoption.py", "exit": 0, "why": "31 passed including the new sample-README pin"}
{"t": "~00:15Z", "stamp": "derived", "cmd": "parse 229 floor lane logs at 8b4a44baa: find 218 rows (110/73/31/4); owns 1; measure 1; search 1; concepts 8", "exit": 0, "why": "retirement rule check: find/lake met; owns/measure did not -> restored"}
{"t": "~00:40Z", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_owns.py scripts/tests/test_measure.py scripts/tests/test_explain_provenance.py scripts/tests/test_parameter_proofs.py scripts/tests/test_verify_changed.py scripts/tests/test_trial_report.py harness/devx/tests/test_worklog_lint.py", "exit": 0, "why": "183 passed after the restore"}
{"t": "~00:50Z", "stamp": "derived", "cmd": "uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "parameter-proofs 17/17, scenarios 49, parity 77 green; sabotage 66/69 (3 baseline red, context-map stale)"}
{"t": "~01:00Z", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 104, projection quotes, report, EXPECTED 208, reachable 358"}
{"t": "~01:10Z", "stamp": "observed", "cmd": "uv run python scripts/vocab.py; uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "vocab 0 red; log-lint 0 red"}
```

## 1. Where I started, and why there

The review of `recon-verbs-debloat-1` at `5c9380315` (receipt `reviews/recon-verbs-debloat-1.json`)
had one blocker and six followups. The blocker: tracked `evidence/adoption-sample/README.md` still
advertised retired `make lake`, which exits 2 (`No rule to make target 'lake'`), while the same
command with `make adoption` exits 0. The followups: the worklog §3 "superseded" cell for
`owns`/`measure` had no ≥2-lane evidence, three counts in §4 disagreed with the tool output,
`STUDIES.md:40` left `make find` unlabelled, `census_classes.py` kept rows for the deleted
`measure.py`/`owns.py`, and the `KIT` attribution ("four HEAD.md verbs") was untrue.

## 2. The recon that paid, and the recon that did not

Paid: counting the retired and candidate-superseding verbs over the 229 tracked floor lane logs at
`8b4a44baa` — it showed the retirement rule was met for `find` (218 §10 rows: 110 not_used / 73
not_known / 31 not_needed / 4 wrong_shape) and `lake` (`make adoption` runs in the selftest row
and is named in 15 floor lane logs' `make selftest`), and **not** met for `owns` or `measure`
(1/229 lane log each, `not_used`, 0 guarded receipts ever; `make search` 1/229, `make concepts`
8/229 — 2 with exit-0 `--write` LOG rows — neither answers the owns/measure question).
Did not pay: trying to keep the "superseded" wording by stretching the lane count; the rule is
mechanical and the pass-1 brief itself said "if one of them fails the rule, leave it".

## 3. Decisions, and what decided them

**Restored `make owns` and `make measure`** (the pass-1 brief's "if one of them fails the rule,
leave it"): targets + recipes, `scripts/owns.py`, `owns_index.py`, `measure.py`,
`explain_discovery_pages.py`, `test_owns.py`, `test_measure.py`, the `selftest.toml` instruments,
the `parameter_proofs.toml` owns instrument + proof, `explain` NonGate rows, provenance rows,
`trial_report.TOOLS`, the `verify_changed` `make owns TERM=` plan line and its sabotage row.
`make find` and `make lake` stay retired (rule met, §2). `concepts.py` keeps `make find`'s
implementation deleted.

**Blocker fix:** `evidence/adoption-sample/README.md` now names `make adoption` everywhere (the
recipe exits 0 against the sample); `scripts/tests/test_adoption.py` pins the README command and
forbids `make lake` from returning. `git grep "make lake"` has no other live caller (only dated
lane logs and this lane's history).

**Docs:** `STUDIES.md:40` labels `make find` retired and names `make search TERM=<word>`;
`WORKLOG.md` §10 + `HOWTO-report.md` say what `KIT` actually is (`explain`, `cost`, `verdict`,
`lanes`); `TOOLBELT.md` records the honest applied paragraph (find + lake retired; owns/measure
restored).

**`census_classes.py`:** the rows at lines 48 and 50 for `scripts/measure.py` and `scripts/owns.py`
are correct again now that the scripts exist; the census re-derives to **104** modules and
`rederive.py` reports every pin matches.

## 4. Verification

See the report; owning tests `test_adoption`, `test_owns`, `test_measure`, `test_explain_provenance`,
`test_explain`, `test_parameter_proofs`, `test_verify_changed`, `test_trial_report`,
`test_worklog_lint`, `test_projection_census`, `test_concepts`, `test_check_examples`,
`test_lanes_claim_verbs`, `test_script_cli_imports`. Walls: parameter-proofs **17/17**,
scenarios 49, parity 77, sabotage **69/69 BITE**. `vocab.py` 0 red, `log-lint` 0 red,
`rederive.py` every pin matches, `context_map.py --check` green at the final tip. Final
`log-lint`: §10 219 enforced, LOG 221 enforced, 0 red; `tip-audit --require-tip`: 91/92 (the one
red is the lander's `suite green` receipt, absent on a lane), all four walls green at the stamp.
`make verify-changed BASE=8b4a44baa` selected 69 test file(s) and exited 2 **NOT MEASURED**: the
tests child hit its own timeout (exit 124; static 23.3 s + tests 603.7 s = 634.9 s) with 0 results;
a first bounded call reached 902/1014 nodes in 510 s with no failure printed (§10). Owning tests
ran directly and green.

## 5. Honest numbers

`explain ARGS=--map`: **115 targets** (117 base − find − lake), alias 2, non-gates 75, queue 31,
0 unclassified. Scripts 208 (`scripts.toml` ceiling 209, EXPECTED 208). Census 104 modules.
`vocab.py`: 0 red, 48 planned (admitted absent) at this tip (47 right after the restore; 51 at the
pass-1 tip, when the four owns/measure mentions were admitted absent; this lane's own docs add one
admitted mention).

## 8. Handoff

`make find` and `make lake` are gone; `make owns TERM=<word>` and `make measure TERM=<noun>` are
live again. The sample README and `ADOPTION.md` both print the same `make adoption` recipe and a
test pins the README. §10 is one row per tool considered or `none needed: <why>`; `KIT` is the
four old kit verbs minus `make find`.

## 10. Tools I did not use, and why

- `make lane-start` — `not_run`: memguard queue; wrote the header and `## LOG` block by hand.
- `make log-lint` — `not_run`: ran `harness/devx/worklog_lint.py` directly for the same reason.
- `make find` / `make lake` — `not_present`: retired on this branch.
- `make owns` / `make measure` — `not_used`: restored by this lane; their tests ran, not the pages.
- `make search` / `make concepts` — `not_used`: `git grep` and the lane-log count answered this pass.
- `make verify-changed` — `blocked`: the tests child exited 124 (its own timeout) at 603.7 s with
  0 results, so it printed `NOT MEASURED` (exit 2); owning tests run directly.
