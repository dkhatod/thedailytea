# surface-ratchet-pass2 — work log

**Wall clock:** 2026-12-16T14:51:10-05:00 → 2026-12-16T15:15:00-05:00 (~24 min)   **Commands:** ~14   **Guarded seconds:** ~193
**Tip at start:** 8c7d233b6   **Tip at end:** see commit   **Files touched:** 7

## LOG

```jsonl
{"t": "2026-12-16T14:51:10-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~19:12Z", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_explain_targets.py -q", "exit": 1, "why": "red before: test_the_doc_quotes_the_consumer_counts_the_census_holds, doc (83,40,11,20,12) vs census (85,40,12,20,13)"}
{"t": "~19:14Z", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_explain_targets.py -q", "exit": 0, "why": "green after §6 rows+sum update: 24 passed"}
{"t": "~19:15Z", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_explain*.py scripts/tests/test_tool_inventory.py -q", "exit": 0, "why": "61 passed"}
{"t": "~19:20Z", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census re-derived on the dirty tree: new pass2 worklog moved explain records 13->14 and tip-audit records 16->17; EXPECTED and reachable unchanged"}
{"t": "~19:22Z", "stamp": "derived", "cmd": "make check-sizes-changed BASE=8c7d233b6", "exit": 0, "why": "1 changed file checked, explain_provenance.py 698/700, 0 over budget/ceiling"}
{"t": "~19:23Z", "stamp": "derived", "cmd": "make verify-static-delta BASE=8c7d233b6", "exit": 0, "why": "ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing; PASS"}
{"t": "~19:25Z", "stamp": "derived", "cmd": "make verify-changed BASE=8c7d233b6", "exit": 0, "why": "selected 14 of 817 test files; 202 passed, 1 skipped; static 9.9 s + tests 126 s"}
{"t": "~20:10Z", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "at clean commit d51b7b60c: census/EXPECTED/reachable/report unchanged; all 4 wall inputs moved because scripts/explain_provenance.py is a wall input, so walls-refresh re-read and signed them at d51b7b60c (sabotage 111.4 s, parameter-proofs 63.5 s, scenarios 6.2 s, parity 11.5 s)"}
```

## 1. Where I started, and why there

The review `reviews/surface-ratchet.json` named one blocker: the census re-derive on `lane/surface-ratchet`
moved `evidence/projection/census.json` (explain 83→85, docs 11→12, records 12→13; tip-audit 52→53,
records 15→16) while `docs/projection-layer-design.md` §6 still quoted the old table and sum. I created
the `lane/surface-ratchet-pass2` worktree off `lane/surface-ratchet` at `8c7d233b6` (not merged into
`origin/land/final5`; `git merge-base --is-ancestor` returned false) and reproduced the red with the
two owning test files: 1 failed, 23 passed.

## 2. The recon that paid, and the recon that did not

Paid: reading `evidence/projection/census.json` at the tip directly — its `consumers` said explain
85/40/12/20/13, selftest 82/29/7/21/25, tip-audit 53/24/3/10/16, scorecard 43/18/11/2/12, so the doc
fix was arithmetic against a measured owner, not the review's old sha. Paid: reading `PROVENANCE`'s
`tip-audit` row next to `harness/selftest.toml:114` (`[[registered]]`) and `.github/workflows/verify.yml:111-112`:
the invoker cell `gate:selftest` was stale for the same reason as the prose (registered is named, not run;
verify.yml invokes the script directly), so it moved to `ci:verify.yml` per the `Provenance` convention.
Bought nothing: re-reading the blind review's long gap paragraph.

## 3. Decisions, and what decided them

- Update §6 rows and the sum to the census at this tip: explain 85/40/12/20/13, tip-audit 53/24/3/10/16,
  sum `85 + 82 + 53 + 43 = 263`. Reversible: three lines in the doc.
- Fix the `tip-audit` PROVENANCE cell where the fact lives: `harness/selftest.toml` says
  `[[registered]]` (named, not run) and `verify.yml:111-112` runs `uv run python scripts/tip_audit.py
  --require-tip`; the row now declares `ci:verify.yml` and says so in `declared`, with the receipt and
  wall-watches sentence kept. Reversible: one row edit.
- Correct the worklog's CI claim rather than change `.github/workflows/verify.yml`: `verify.yml:181`
  runs `pytest backend/tests harness/tests` only; CI covers `scripts/tests` through nightly's
  `scripts-tests` job (`nightly.yml:950-953`, `known_reds.py`). Fixing the CI step is a separate
  CI/harness owner decision; reported, not changed here.
- Leave `SURFACE_PINS = {targets: 109, deletion_queue: 31, unaudited: 1}` unchanged: the three owners
  still measure exactly 109 (`len(tree_census(GATE_IDS).targets)`), 31 (`len(deletion_queue(PROVENANCE))`)
  and 1 (unaudited row) at this tip.

## 4. Dead ends, with their price

None beyond a wrong first read of `tree_census` as a sized object (it returns a `Census` whose `.targets`
is the collection); fixed in one command. `make lane-start` waited 12 min on capacity holders (other
lanes' pytest recount runs), untimed in the task budget beyond the printed 692→714 s.

## 5. What I could not find

No target that renders the PROVENANCE `invoker`/`declared` cell in `make explain --map` (the map prints
catalogue rows, not provenance prose), so the prose correction is guarded by tests reading `PROVENANCE`,
not by a rendered page. A `make explain ARGS=--provenance` or a `make card` line for cells would make
prose drift visible to a reader instead of only to the table owner.

## 6. Where I waited

`make lane-start` waited ~714 s on the shared capacity guard (printout: `cpu 4/4 held by uv run python
scripts/pytest_counts.py`). `rederive.py` at the clean commit waited ~193 s while `walls-refresh`
re-read the four walls its input set moved (sabotage 111.4 s, parameter-proofs 63.5 s, scenarios 6.2 s,
parity 11.5 s; `scripts/explain_provenance.py` is a declared wall input for all four). Every other
command was seconds.

## 7. What I would delete, and what I would keep

Delete: the stale line-number citations in §6's `tip-audit` row (`explain_gate_instruments.py:50`,
`explain_provenance.py:569`, `explain_shape_steps.py:41`), which had already shifted before this lane;
left untouched here to keep the diff to the blocker and its two followups. Keep: the census test that
caught this drift, and `rederive.py` being run at the final commit — a doc row is a hand copy of a
derived number and needs its own printed check.

## 8. What I would tell the next lane, in three lines

Re-run `evidence/projection/census.py` after you commit the worklog and STATE version, because both
count as consumer files when they name a tool; then update `docs/projection-layer-design.md` §6 rows
and sum to the new census. Run `rederive.py` at the final clean commit to prove it cannot move again.
If a tool's invoker moved between `[[instrument]]` and `[[registered]]` or into a workflow `run:` line,
correct the `Provenance` row's `invoker` and `declared` together, not just the sentence.

## 9. Honest numbers

- Red-before: 1 failed, 23 passed at `8c7d233b6` (evidenced: pytest output); green-after: 24 passed with
  the doc update (evidenced: pytest output); explain-family + inventory: 61 passed (evidenced).
- Pins verified at tip: 109 / 31 / 1 against their three owners (evidenced: script output).
- `verify-changed BASE=8c7d233b6`: 202 passed, 1 skipped, 14 of 817 files selected, exit 0 (evidenced);
  `verify-static-delta`: 0 introduced / 0 pre-existing, PASS (evidenced); `check-sizes-changed`:
  explain_provenance.py 698/700, 0 over (evidenced).
- Wall wait: 714 s on lane-start capacity guard (evidenced: make output); no other wait ≥ 30 s.

## 10. Tools I did not use, and why

- `make find` — not_needed: the review named every file to read.
- `make explain` — not_used: the census owners and tests were direct reads; the census JSON is the
  measured owner for the row counts.
- `make cost` — not_run: no large command was launched.
- `make verdict` — not_run: the red was the review's named blocker, reproduced directly.
- `make lanes` — not_run: the brief named the worktree and I worked in it (new branch).
- `make verify-fast`/`verify-full` — not_run: lane rule; scoped checks only.
- OptMem — skipped per lane instructions.
