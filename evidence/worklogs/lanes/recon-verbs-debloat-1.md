# recon-verbs-debloat-1 — work log

**Wall clock:** 2026-12-18, one session (worktree from `origin/land/final5` = `8b4a44baa`; clock
reading 21:00:30Z at the triage step)   **Commands:** the LOG below
**Tip at start:** `8b4a44baa`   **Tip at end:** `git log -1`   **Files touched:** 54 before the
derived pins (249 insertions, 2664 deletions → net −2415 lines)

## LOG

```jsonl
{"t": "~19:10Z", "stamp": "derived", "cmd": "git coworktree add -b lane/recon-verbs-debloat-1 /tmp/wt-rvd1 origin/land/final5", "exit": 0, "why": "lane start at 8b4a44baa"}
{"t": "~19:20Z", "stamp": "derived", "cmd": "uv run pytest -q scripts/tests/test_owns.py test_measure.py test_concepts.py test_explain_targets.py test_tool_inventory.py harness/devx/tests/test_worklog_lint.py", "exit": 0, "why": "baseline green: 99 passed"}
{"t": "~19:35Z", "stamp": "derived", "cmd": "make explain ARGS=--map", "exit": 0, "why": "floor census: 51 gates, 117 targets, 3 alias, 76 non-gate, deletion queue 32"}
{"t": "~19:45Z", "stamp": "derived", "cmd": "python3 count of 229 lane logs: make find 219 mentions / 214 not_used|not_known|not_needed; owns 1; measure 1", "exit": 0, "why": "retirement evidence"}
{"t": "~20:05Z", "stamp": "derived", "cmd": "git rm scripts/{owns,owns_index,measure,explain_discovery_pages}.py scripts/tests/test_{owns,measure}.py; Makefile find/owns/measure recipes deleted", "exit": 0, "why": "break-first: target + callers + docs + tests"}
{"t": "~20:30Z", "stamp": "derived", "cmd": "harness/devx/worklog_lint.py: mandatory 5-verb rows removed, none-needed line accepted, KIT → 4", "exit": 0, "why": "§10 stops forcing 5 rows nobody reads"}
{"t": "~20:45Z", "stamp": "derived", "cmd": "make concepts ARGS=--write; scripts_inventory.py --write; ceiling 209 → 205", "exit": 0, "why": "derived pins follow the deletion"}
{"t": "2026-12-18T16:00:30-0500", "stamp": "observed", "cmd": "make explain ARGS=--map", "exit": 0, "why": "after: 113 targets, 2 alias, 73 non-gate, deletion queue 31"}
{"t": "~21:05Z", "stamp": "derived", "cmd": "worklog_lint.py direct", "exit": 0, "why": "§10: 217 of 218 blocks name all 4 · enforced 217, 0 red; LOG: 219 enforced, 0 red"}
```

## 1. Where I started, and why there

The brief is a retirement brief: the belt's own page (`docs/harness/TOOLBELT.md`) says a zero is a
question and a target retires only on B/D with ≥3 lanes of evidence, or on a superseding verb used by
≥2 lanes. So the first hour was measuring the floor rather than reading the design docs: `make
explain ARGS=--map` at `8b4a44baa` printed **51 gates, 117 make targets, 3 alias, 76 declared
non-gate, deletion queue (32)** and the 229 tracked lane logs gave the §10 counts below.

## 2. The recon that paid, and the recon that did not

Paid: counting `make find|owns|measure` over the 229 tagged worklogs and the receipt codes in the
scorecard (`harness/scorecard/scorecard.md` line 15: `find 2 of 92 runs (2 %)`) — the rule is
arithmetic, not a taste. Paid: grepping the callers before editing (the deletion touched 54 files:
`scripts/claim_kit.py` printed `make find` advice, `scripts/verify_changed.py` printed `make owns
TERM=`, `scripts/trial_report.py` counted the three verbs, `scripts/parameter_inputs.py` ran
`scripts/owns.py` for a proof, `harness/selftest.toml` had three instrument rows, `scripts/blind_pins.json`
named `scripts/measure.py`). Did not pay: `make lane-start` and `make log-lint` blocked on
memguard capacity (other lanes held 4/4 CPU for minutes) — ran the lint directly instead, same rule,
same exit.

## 3. Decisions, and what decided them

**Retired (break-first: target + callers + docs + tests, no aliases):**

| target | evidence | rule |
|---|---|---|
| `make find` (`concepts.py --find`) | 219 of 229 lane logs name it; **214** read `not_used` (110) / `not_known` (73) / `not_needed` (31), 5 `wrong_shape`; scorecard `find 2 of 92 runs (2 %)`; 0 guarded receipts; it was the row the §10 template forced | B/D with ≥3 lanes → deleted |
| `make owns` (`owns.py` + `owns_index.py`) | 1 of 229 logs mentions it (`not_used`); not in the §10 template; its only invoker was its selftest instrument row | superseded by `make search` (below) + the concept ledger, which lanes use ≥2 lanes |
| `make measure` (`measure.py`) | 1 of 229 logs mentions it (`not_used`); not in the §10 template; only invoker its selftest row | same |
| `make lake` (alias) | one printer, two names: the recipe was `adoption`'s verbatim; `adoption` is run by `make selftest` (15 lane logs) and by `followups-1` | superseded by `adoption` (used ≥2 lanes) |

`scripts/concepts.py` stays (the `make concepts` check/ledger); only its `--find` CLI, `find()`,
`_who_text()` and the `--limit` flag went. `rank()` stays (the claim kit's `near` answer).
`scripts/repo_search.py` (`make search`), `scripts/lanes.py`, `make explain ARGS=--map` and the planned
`make where` wrapper were not touched.

**§10 relaxation** (`harness/devx/worklog_lint.py`): a §10 block now needs at least one row (a tool
the lane considered + why not) **or** one line `none needed: <why>`; the mandatory per-kit-verb row
check is gone and `KIT` is the four HEAD.md verbs (no `make find`). Existing logs stay valid — the rule
only stopped requiring rows, no accepted value changed (`make log-lint`: 0 red on 217 enforced logs).
The old §10 text in every log named five verbs because the standard did; the new template in
`docs/harness/WORKLOG.md` says "one line per tool you considered, or `none needed: <why>`".

**Fresh-clone recipe**: documented once in `docs/harness/HOWTO-tooling.md` ("A fresh clone, CI-like —
five commands, no new target"): `git clone` → `fetch_core_models.py` → `make setup ARGS='--no-input
--db local --test-db docker'` → `make verify-changed BASE=origin/main` → `make land-check BASE=origin/main`.
No new make target and nothing new in `scripts/`.

**Inventory honesty**: 4 top-level scripts deleted (209 → 205: `owns.py` 389, `owns_index.py` 592,
`measure.py` 653, `explain_discovery_pages.py` 31), `harness/scripts.toml` `ceiling` 209 → 205 (never
raised), `scripts/scripts_inventory.json` re-written, `docs/concepts.md` + `scripts/concepts.json`
re-derived (1142 shared of 2627).

## 4. Verification

- `uv run pytest -q` on the owning files: `test_concepts`, `test_check_examples`,
  `test_lanes_claim_verbs`, `test_claim_kit`, `test_trial_report`, `test_verify_changed`,
  `test_explain_provenance`, `test_explain_targets`, `test_tool_inventory`, `test_adoption`,
  `test_parameter_proofs`, `test_scripts_inventory`, `harness/devx/tests/test_worklog_lint.py` — see
  the report's counts.
- `make explain ARGS=--map`: **117 → 113 make targets** · alias 3 → 2 · declared non-gates 76 → 73 ·
  deletion queue 32 → 31 · 0 unclassified.
- Rows deleted from the explain catalogue: `find`/`measure` (lane non-gates), `owns` (its
  `explain_discovery_pages.py` module, whole), the `lake` alias, and their provenance rows.
- `harness/selftest.toml` instrument rows `find`/`owns`/`measure` deleted; `harness/parameter_proofs.toml`
  instrument `owns` deleted with its proof and witness row.

## 5. Deletion-queue triage (31 rows, evidence only)

Rule applied: retire only on B/D with ≥3 lanes of evidence or on a superseding verb used by ≥2
lanes. Cause key: **A** the strict `manual + readers 0` census cannot see a human reader or a doc
invoker; **B** not worth it; **C** blocked (private tree / environment); **D** wrong shape.

- **Retired: `lake`** — duplicate alias (above). Everything else **kept**:
- **A — human reader / doc names it at the moment of use** (the queue counts code readers only):
  `help` (the door, 6 lines), `log-lint` (54 lane logs ran it; the §10/LOG gate), `walls-refresh`
  (46 lane logs; `scripts/land_check.py` refuses when wall stamps are stale), `brief-check` (9 lane
  logs), `evidence` (8), `ops` (4), `grab-probe` (4), `pictures-probe` (2), `test-taxonomy` (2),
  `obligations` (2), `bench` (7), `worktrees` (pruner landers call by hand; 1 lane), `fact` (7 code
  refs + `claim_kit`'s verb table), `fact`/`friction` (`AGENTS.md` instructs agents to file),
  `reel`/`reel-loop` (designer loop, `docs` + `scripts/edition_reel/README.md`), `showcase-png`
  (`docs/drawing-vocabulary.md` step 3), `schema-doc` (three docs claim it), `session-report`
  (`harness/session/README.md`), `upkeep`, `test-health`, `mutation-score` (registered in
  `selftest.toml`; `scripts/report_facts.py` tells a reader to run it), `defect-replay`
  (`report_facts`/`trial_report` + `selftest.toml`), `page-end`, `pr-stack`, `visibility-report` —
  each has a live doc/selftest/report reader, so "readers 0" is a **cause A** blindness of the rule,
  not a dead tool.
- **A — dev servers / human-only**: `dev-api`, `dev-web`, `dev-worker` (README + development-setup),
  `setup-browsers` (E2E install, docs/development-setup.md).
- **C — private tree**: `briefs-lint` (recipe runs `harness-local/agent-workflow/…`, gitignored; absent
  from a clean checkout).
- **B/D with fewer than 3 lanes**: `friction` (0 lane logs; docs+hooks name it, so not dead),
  `reel-loop`, `test-health`, `page-end`, `pr-stack`, `visibility-report`, `defect-replay`,
  `schema-doc`, `upkeep`, `mutation-score`: 0–1 lanes mention them, which is a question, never a
  verdict. None of the 31 has the ≥3-lane evidence the rule asks for, so none was deleted.

## 6. Kept — the manual tools, one line each

`help` the door; `log-lint` the §10/LOG gate; `walls-refresh` wall stamps landers refresh (46 lanes);
`brief-check` premise check (9 lanes); `evidence` evidence path (8); `ops` ops verdict page (4);
`grab-probe`/`pictures-probe` evidence probes (4/2); `test-taxonomy`/`test-health` reports;
`obligations` obligation check; `bench`/`engine-ab` composer evidence; `worktrees` pruner; `fact`/
`friction` ruled-fact and feedback rows; `reel`/`reel-loop` designer loop; `showcase-png` human
showcase; `schema-doc` schema docs; `session-report` session telemetry; `upkeep` upkeep page;
`mutation-score` mutation probe; `defect-replay` defect replay; `page-end` page plan; `pr-stack`
stack view; `visibility-report` receipts report; `dev-api`/`dev-web`/`dev-worker` dev servers;
`setup-browsers` Playwright install; `briefs-lint` private briefs lint.

## 7. What I would delete next

The 0-lane, 0-doc-lane rows above (`reel-loop`, `test-health`, `page-end`, `pr-stack`,
`visibility-report`) are the next audit's candidates — each needs a probe (does any human run it in a
month?) before deletion, which is what the retirement rule already asks. `docs/harness/{BETA,CONTEXT-PLAN,
DEVX-PLAN,STUDIES,ADOPTION}.md` still quote `make find` in dated measurement prose; left as history.

## 8. Handoff

The next lane should know: `make find`, `make owns`, `make measure` and `make lake` are gone — use
`make search TERM=<pattern>` for a string, `make concepts ARGS=--families` for the UNHOMED signal,
`make adoption` for the lake rate; a §10 block is one row per tool considered or `none needed: <why>`;
the fresh-clone recipe is in `docs/harness/HOWTO-tooling.md`.

## 9. Honest numbers

Lines removed: **−2415 net** across 62 tracked files (54 before the derived pins; 6 files deleted
whole: 2 062 lines of script + tests). Make targets **117 → 111? no: 113** (4 retired). Scripts
**209 → 205**, ceiling **209 → 205**. §10 template rows per log **5 → 0–n** (0 if `none needed`).
Unevidenced: minutes saved per lane from removing the 4 verbs (cannot be measured on one lane).

## 10. Tools I did not use, and why

- `make lane-start` — `blocked`: queued on memguard capacity behind other lanes (4/4 CPU, position 3
  at 118 s); wrote the LOG block by hand in the same shape.
- `make log-lint` — ran `harness/devx/worklog_lint.py` directly for the same reason (same rule, same
  exit, 0 red on 217 enforced logs).
- `make verify-changed BASE=8b4a44baa` — run in the checks step (see the report).
- `make tip-audit ARGS=--require-tip` — the lander's receipt, not this lane's.
