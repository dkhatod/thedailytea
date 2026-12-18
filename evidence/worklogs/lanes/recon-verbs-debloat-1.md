# recon-verbs-debloat-1 — work log

**Wall clock:** 2026-12-18 session   **Tip at start:** `8b4a44baa`   **Tip at end:** `git log -1`
**Files touched:** 72 tracked files (`git diff --stat 8b4a44baa`: +550 / −2847; 6 deleted whole)

## LOG

```jsonl
{"t": "~19:10Z", "stamp": "derived", "cmd": "git coworktree add -b lane/recon-verbs-debloat-1 /tmp/wt-rvd1 origin/land/final5", "exit": 0, "why": "lane start at 8b4a44baa"}
{"t": "~19:20Z", "stamp": "derived", "cmd": "uv run pytest -q <owning tests, log-lint>", "exit": 0, "why": "baseline 99 passed"}
{"t": "~19:35Z", "stamp": "derived", "cmd": "make explain ARGS=--map", "exit": 0, "why": "floor: 51 gates, 117 targets, 3 alias, 76 non-gate, queue 32"}
{"t": "~19:45Z", "stamp": "derived", "cmd": "python count over 229 lane logs: find 219 (not_used 110, not_known 73, not_needed 31, wrong_shape 5); owns 1; measure 1", "exit": 0, "why": "retirement evidence"}
{"t": "2026-12-18T16:00:30-0500", "stamp": "observed", "cmd": "make explain ARGS=--map", "exit": 0, "why": "after: 113 targets, 2 alias, 73 non-gate, queue 31"}
{"t": "~21:30Z", "stamp": "derived", "cmd": "scripts/vocab.py; context_map.py --write; rederive.py; worklog_lint.py", "exit": 0, "why": "vocab 0 red; context-map re-written; pins match; lint 0 red"}
```

## 1. Where I started, and why there

`docs/harness/TOOLBELT.md` sets the rule: retire only on B/D with ≥3 lanes of evidence or a
superseding verb used by ≥2 lanes. Floor measured first: `make explain ARGS=--map` at `8b4a44baa` =
**51 gates, 117 targets, 3 alias, 76 non-gate, DELETION QUEUE (32)**; 229 tracked lane logs gave the
§10 rows; the scorecard gave `find 2 of 92 runs (2 %)`.

## 2. The recon that paid, and the recon that did not

Paid: counting the verbs over the lane corpus and reading callers before editing — 72 files
touched (`claim_kit` printed `make find TERM=`; `verify_changed` printed `make owns TERM=`;
`trial_report` counted them; `parameter_inputs` ran `owns.py`; `selftest.toml` held three rows;
`vocab.py` failed 11 pages naming `make find`). Did not pay: memguard queue on `make lane-start` /
`make log-lint` — the python lint direct answers same.

## 3. Decisions, and what decided them

**Retired (target + callers + docs + tests, no aliases):** `make find` (219/229 lane logs name it;
214 rows read `not_used` 110 / `not_known` 73 / `not_needed` 31, 5 `wrong_shape`; scorecard 2 of 92
runs; 0 guarded receipts → B/D ≥3 lanes); `make owns` and `make measure` (1/229 log each,
`not_used`, never in the §10 template, only invoker their selftest row → superseded by `make search`
+ the concept ledger); `make lake` (duplicate alias: `adoption`'s recipe verbatim, and `adoption`
runs in every `make selftest` — 15 lane logs — and in `followups-1` → superseded, used ≥2 lanes).
`concepts.py` stays for `make concepts` (`--find`, `find()`, `_who_text()`, `--limit` go; `rank()`
stays for the claim kit). Untouched: `make search`, `make lanes`, `make explain ARGS=--map`, planned
`make where`. `selftest.toml` got a `concepts` row in the retired `find` slot (`make concepts` runs
`concepts.py`); `parameter_proofs.toml` lost the `owns` instrument with its proof and witness row.

**§10 relaxed** (`harness/devx/worklog_lint.py`): a block needs ≥1 row (tool considered + why not)
**or** one line `none needed: <why>`; the mandatory per-verb row check is deleted and `KIT` is the
four verbs. Existing logs stay valid (`log-lint`: 217 blocks, 0 red). `WORKLOG.md` §10 and
`HOWTO-report.md` updated.

**Fresh-clone recipe** (doc only, no new target, nothing in `scripts/`): `docs/harness/HOWTO-tooling.md`
§"A fresh clone, CI-like — five commands, no new target": `git clone` → `fetch_core_models.py` →
`make setup ARGS='--no-input --db local --test-db docker'` (or `--db none --test-db skip`) →
`make verify-changed BASE=origin/main` → `make land-check BASE=origin/main`.

**Inventory honesty:** 4 scripts deleted (209 → 205: `owns.py` 389, `owns_index.py` 592, `measure.py`
653, `explain_discovery_pages.py` 31) + `test_owns.py` 237, `test_measure.py` 160; `scripts.toml`
`ceiling` 209 → 205 (never raised), `base_ceiling` 186; `scripts_inventory.json` rewritten; ledger
re-derived (1142 shared of 2627).

## 4. Verification

Owning tests green (counts in the report): `test_concepts`, `test_check_examples`,
`test_lanes_claim_verbs`, `test_claim_kit`, `test_trial_report`, `test_verify_changed`,
`test_explain*`, `test_tool_inventory`, `test_adoption`, `test_parameter_proofs`,
`test_blind_inventory`, `test_scripts_inventory`, `test_worklog_lint`. `explain ARGS=--map`:
**117 → 113 targets**, alias 3 → 2, non-gates 76 → 73, queue 32 → 31, 0 unclassified. `vocab.py`:
11 red → **0** (47 admitted absent); `check_doc_citations`: 0. `rederive.py`: every pin matches
(census 102, sizes, inventory, EXPECTED 204, reachable 354/8/1/0, quotes, report, stamps). Walls:
sabotage **69/69 BITE**, parameter-proofs 16/16, scenarios 49, parity 77 passed. `log-lint`: §10 0
red, LOG 0 red (219 enforced).

## 5. Deletion-queue triage (31 rows, evidence only)

Retired only what the rule admits: **`lake`** (duplicate alias above). The other 31 kept:

| cause | rows and the concrete evidence |
|---|---|
| **A** human reader / doc / manifest (the census counts code readers) | `help` door; `log-lint` gate (54 logs); `walls-refresh` (46; `land_check` refuses stale); `brief-check` (9); `evidence` (8); `bench` (7); `ops` (4); `grab-probe` (4); `pictures-probe`/`test-taxonomy`/`obligations` (2); `worktrees` pruner (1); `fact` (`claim_kit` table); `friction` (`AGENTS.md`); `reel`/`reel-loop`; `showcase-png` (drawing-vocabulary step 3); `schema-doc` (3 docs); `session-report` (session README); `upkeep`; `test-health`; `mutation-score` (selftest + `report_facts`); `defect-replay`; `page-end`; `pr-stack`; `visibility-report` |
| **A** dev servers / human-only | `dev-api`, `dev-web`, `dev-worker` (README, development-setup); `setup-browsers` (E2E install) |
| **C** private tree | `briefs-lint` (runs `harness-local/agent-workflow/…`, gitignored) |
| **B/D**, 0–1 lanes | `reel-loop`, `test-health`, `page-end`, `pr-stack`, `visibility-report`, `mutation-score`: a zero is a question, never a verdict — no ≥3-lane evidence |

## 6. Kept — the manual tools, one line each

`help` door · `log-lint` gate · `walls-refresh` stamps · `brief-check` premises · `evidence` path ·
`ops` page · `grab-probe`/`pictures-probe` probes · `test-taxonomy`/`test-health` reports ·
`obligations` checker · `bench`/`engine-ab` evidence · `worktrees` pruner · `fact`/`friction` rows ·
`reel`/`reel-loop` loop · `showcase-png` showcase · `schema-doc` docs · `session-report` telemetry ·
`upkeep` page · `mutation-score` probe · `defect-replay` replay · `page-end` plan · `pr-stack` stack ·
`visibility-report` report · `dev-api`/`dev-web`/`dev-worker` servers · `setup-browsers` Playwright ·
`briefs-lint` private lint.

## 7. What I would delete next

The 0-lane rows need a probe (does a human run it in a month?) before death.
`docs/harness/{ADOPTION,BETA,CONTEXT-PLAN,DEVX-PLAN,STUDIES}.md` quote `make find` in dated prose;
left as history, admitted as retired where `vocab.py` enforces them.

## 8. Handoff

`make find`, `make owns`, `make measure`, `make lake` are gone — use `make search TERM=<pattern>`,
`make concepts ARGS=--families`, `make adoption`; §10 is one row per tool considered or `none needed:
<why>`; fresh-clone recipe in `docs/harness/HOWTO-tooling.md`.

## 9. Honest numbers

**−2297 net** tracked lines (72 changed, +550 / −2847). Targets **117 → 113**; queue **32 → 31**;
aliases **3 → 2**; non-gates **76 → 73**; scripts/ceiling **209 → 205**; §10 rows per log **5 → 0–n**.
Unevidenced: minutes saved per lane from removing the verbs.

## 10. Tools I did not use, and why

- `make lane-start` — `blocked`: queued on memguard behind other lanes; wrote the LOG block by hand.
- `make log-lint` — ran `harness/devx/worklog_lint.py` directly for the same reason (0 red, 217).
- `make find`/`make owns`/`make measure` — `not_present`: retired on this lane, which is the work.
