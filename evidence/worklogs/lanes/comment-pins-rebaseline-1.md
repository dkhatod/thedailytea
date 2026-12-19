# comment-pins-rebaseline-1 — work log

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin land/final5; git coworktree add -b lane/comment-pins-rebaseline-1 /tmp/wt-cpr1 origin/land/final5", "exit": 0, "why": "floor 746ebe584"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --report --json", "exit": 1, "why": "measure actuals: backend 9124 scripts 4347 harness 2426 evidence 38 frontend 5668 other 477 vs pins 10200/3988/2388/14/6234/470"}
{"t": null, "stamp": "none", "cmd": "grep -rn check_comments Makefile .github/workflows/ harness/bin scripts", "exit": 0, "why": "gate-invocation finding"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py (after data edit)", "exit": 0, "why": "whole-tree green"}
{"t": null, "stamp": "none", "cmd": "git commit a01766302 (rebaseline + decisions + docstring + 2 tests)", "exit": 0, "why": "one dated owner-approved commit"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_check_comments.py -q", "exit": 0, "why": "27 passed, 0.46 s"}
{"t": null, "stamp": "none", "cmd": "python3 probe: old docstring numbers restored in a copy -> pytest -k docstring", "exit": 1, "why": "red-first proof for the docstring guard"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 746ebe584 (after editing three existing comment lines)", "exit": 1, "why": "my own edits counted as 3 added unmarked comments"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 746ebe584 (after marking/deleting those three)", "exit": 0, "why": "0 added"}
{"t": null, "stamp": "none", "cmd": "probe: unmarked probe file + --changed 746ebe584", "exit": 1, "why": "changed semantics unchanged"}
{"t": null, "stamp": "none", "cmd": "git commit c8c3fe291 (land_check comments stage + eight-stage prose)", "exit": 0, "why": "wiring"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_check*.py scripts/tests/test_explain_targets.py scripts/tests/test_land_train.py -q", "exit": 0, "why": "100 passed, 17.9 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --write --area scripts", "exit": 0, "why": "scripts 4347 -> 4344, the sanctioned sweep path"}
{"t": null, "stamp": "none", "cmd": "git commit f69410109 (lower scripts row; docstring rows follow)", "exit": 0, "why": "sweep"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=746ebe584", "exit": 0, "why": "9 files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 746ebe584", "exit": 0, "why": "PASS new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 746ebe584", "exit": 0, "why": "no seam touches"}
{"t": "2026-12-19T02:52:11Z", "stamp": "observed", "cmd": "date -u +%Y-%m-%dT%H:%M:%SZ", "exit": 0, "why": "clock anchor"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "context-map LAST"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "scripts inventory, census, projection quotes, wall stamps at f81b2b16c"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=746ebe584", "exit": 1, "why": "wall-signal RED before the stamps commit: 4 walls stale"}
{"t": null, "stamp": "observed", "cmd": "make verify-changed BASE=746ebe584 (at 78e699a14)", "exit": 0, "why": "56 of 883 files, 818 passed 1 skipped 0 failed, 456 s"}
{"t": null, "stamp": "observed", "cmd": "make tip-audit ARGS=--require-tip (at 78e699a14)", "exit": 1, "why": "96/97, the one red is the lander's suite receipt (read at f3dab3b70fdc)"}
{"t": null, "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py", "exit": 0, "why": "0 over budget, 29 over ceiling (recorded debt)"}
```

**Wall clock:** start unobserved → 2026-12-19T02:52:11Z   **Commands:** ~45   **Guarded seconds:** unknown
**Tip at start:** 746ebe584   **Tip at end:** in the report (worklog commit)   **Files touched:** 22

## 1. Where I started, and why there

The brief and `docs/harness/HEAD.md`, then `scripts/check_comments.py` (623 lines: the pin file, the
pragma allow-list, `write_pins`'s refusal) and its owning test file, because the whole job is one data
edit plus the question "why did nothing run this gate?". The measurement came second and cost 2.0 s:
`--report --json` on the floor tree gave all six rows including the two the brief did not have
(backend 9 124 vs pin 10 200, frontend 5 668 vs 6 234 — both **under** their pins, so the rebaseline
lowers them and the tree total falls 23 294 → 22 080, while the four rows the brief named were over by
+428 exactly as stated).

## 2. The recon that paid, and the recon that did not

- **Paid (30 s):** `grep -rn check_comments Makefile .github/workflows/ scripts/land_check.py`. It
  settled the gate-invocation question in one shot: the whole-tree form is line 273 of `Makefile`,
  inside `verify-static`'s whole-tree branch only; `verify.yml` calls `make land-check` (never
  `verify-static`); `verify-static-changed` runs `--changed`; `land-check`'s seven stages and
  `static_delta`'s four checks never mention it. Nothing in CI ran the pin gate — that is the whole
  cause of the +428, and the brief's hypothesis was true.
- **Paid:** reading `land_check.run_checks`'s step list and its four owning test files before editing:
  the stage count is asserted in three test files ("7 of 7", "8 of 8") and the order in one list, so
  the wiring was one tuple plus mechanical prose; measured cost of the edit, ~15 min, not the
  "followup brief" the brief allowed as the fallback.
- **Did not pay:** reading `scripts/static_delta.py`'s internals (60 lines) to ask whether the pin gate
  could ride there. It cannot: it answers "is this red mine?" as a *delta against a base*, and a pin
  ratchet is an absolute count; two minutes spent, one rejected option with a reason for the decision
  note.

## 3. Decisions, and what decided them

- **All six rows to actuals, not just the three over.** The brief said "rebaseline to actuals"; the
  two rows under their pins fall as a side effect, which the no-raise rule already allows and which
  tightens the ratchet (backend −476, frontend −566). Recorded in `docs/decisions.md` with the
  before/after per area so the lowering is visible, not silent.
- **A direct data edit, no new flag.** The brief offered "a `--rebaseline` flag or a direct edit";
  a flag would be a permanent second door through a rule the owner wants kept, for a one-time event.
  The guard is a test (`test_whole_tree_write_refuses_a_raise_on_any_row`) that a bare `--write`
  still exits 2 and leaves the file byte-identical.
- **The docstring is a second home for the pin numbers, so it is guarded.** `check_comments.py`'s
  docstring states the rows ("22 077 … 16 409 … 5 668"). `test_docstring_counts_match_the_shipped_pins`
  parses the docstring and compares against `load_pins`; proving it red first took one `sed` on a
  copy (1 failed, 26 deselected) and it caught my own second edit: after the sweep lowered `scripts`
  to 4 344 the docstring said 4 347 and the test failed until I fixed it.
- **The wiring goes in `land_check`, not `verify.yml`.** A CI-only step would leave a lane's own
  `make land-check` green while CI reds; the floor is the one verb CI and the lander both run.

## 4. Dead ends, with their price

- **`static_delta.py` as host for the pin gate** — rejected (see §3), 2 min.
- **`make verify-static-changed`'s empty-branch arm** — it already runs `--changed`; adding the
  whole-tree form there would red every lane for other people's drift, which is the failure the
  delta design exists to avoid. Rejected before editing, 1 min.
- **My own edits reddened `--changed` (3 unmarked comments on edited lines)**, 4 min: the
  `--changed` form counts a *modified* comment line as added. Fixed at the source — one became a
  `# why: … · docs/decisions.md` marker (the ordering constraint is real), two prose lines in the
  review test were deleted — and the sweep then lowered `scripts` 4 347 → 4 344 honestly.

## 5. What I could not find

- No CI job, nightly job or floor verb ran whole-tree `check_comments` before this lane; nothing else
  in the tree quotes the pin totals (checked `docs/`, `scripts/`, `harness/`), so the docstring was
  the only second home.
- An unexplained number in `scripts/explain_gate_lane.py` ("23 326 unmarked comments … counted by
  nothing") is a historical motivation line, not a pin statement; left alone rather than restated.

## 6. Where I waited

- `static_delta --base 746ebe584` and `verify-changed`: the only two waits over 30 s (see the report
  for the measured seconds).

## 7. What I would delete, and what I would keep

- **Delete:** the "seven stages" / "eight stages" prose repeated in six files (land_check docstring,
  land_train, two explain tables, Makefile, verify.yml, HOWTO-tooling). It is a second home that a
  stage count edit must chase; a single count in `land_check` printed from `len(steps)` and quoted
  only there would have made this change one file smaller.
- **Keep:** the one-test guard on the docstring numbers. It is the cheapest possible answer to "the
  number is written twice".

## 8. What I would tell the next lane, in three lines

1. `uv run python scripts/check_comments.py --report --json` is 2.0 s and is the truth for every row;
   any edit that touches an existing comment line trips `--changed`, so mark it or delete it.
2. The whole-tree pin gate now runs in `make land-check` (stage `comments`) — if a lane reds it, the
   fix is delete-the-comment, mark the constraint, or sweep + `--write --area <name>`, never a raise.
3. The pins are a **ratchet, not a target**: a row that is above the count is slack a new unmarked
   comment can hide in; lowering it with `--write` is always in scope.

## 9. Honest numbers

- Actual counts at `746ebe584` (six rows, measured): **evidenced**, `--report --json`, 2.0 s.
- +428 drift and the four over-pins: **evidenced** (4347−3988=359, 2426−2388=38, 38−14=24, 477−470=7;
  359+38+24+7=428).
- The whole-tree gate was in no CI job: **evidenced** (grep over `verify.yml`, `nightly.yml`,
  `land_check.py`, `static_delta.py`, `verify_changed.py` — zero hits).
- Cost of the new stage: **evidenced** 2.0 s whole tree (`time uv run python scripts/check_comments.py`).
- Seconds saved by wiring it: **unevidenced** (no second drift episode to time; the counterfactual is
  the +428 this lane had to reconcile).
- Stage-count prose sites: **evidenced** by grep (six files, 15 lines).
- `make verify-changed BASE=746ebe584` at 78e699a14: **evidenced**, green — 56 of 883 test file(s)
  selected (the diff touches `Makefile` and `verify.yml`, so the selection is wide), 818 passed,
  1 skipped, 0 failed, 456 s, peak 1 243 MB.
- `tip-audit --require-tip` at 78e699a14: **evidenced** 96 of 97; the one red is
  `evidence/suite_green.json` read at `f3dab3b70fdc` — the lander's `make land-suite` receipt at the
  merged tip, never a lane's.
- The first `verify-changed` red was mine and mechanical: **evidenced** — 4 walls stale until
  `scripts/tip_stamps.json` was refreshed and committed (the floor's `wall-signal` stage exists for
  exactly that).

## 10. Tools I did not use, and why (an enum, not a feeling)

- make find — not_used (the brief named the files; git grep on four known paths was faster)
- make explain — not_run (no red gate to read; the owning tests and the gate itself are direct)
- make cost — not_used (longest run was verify-changed, seconds not minutes; no suite started)
- make verdict — not_used (nothing red outside the two changes' own tests, proven by running them)
- make lanes CLAIM — not_used (single-lane worktree; no overlapping edit observed)
- make lane-start — not_present (not invoked; worklog written at the end from the LOG block)
