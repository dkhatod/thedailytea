# explain-step — work log

**Wall clock:** 2026-12-16T10:47:17-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** a556ab616   **Tip at end:** a556ab616   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-16T10:47:17-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git show f683d873a -- .github/workflows/nightly.yml", "exit": 0, "why": "recon: listed the three new nightly setup steps in one call"}
```

## 1. Where I started, and why there

## 2. The recon that paid, and the recon that did not

## 3. Decisions, and what decided them

## 4. Dead ends, with their price

## 5. What I could not find

## 6. Where I waited

## 7. What I would delete, and what I would keep

## 8. What I would tell the next lane, in three lines

## 1. Where I started, and why there

Fetched `origin/land/final5` (now `a19870e5a`, later than the brief's `74379721d`), worktree
`/tmp/wt-estep6` on `lane/explain-step` (reused the branch at the base). Red reproduced:
`test_every_ci_step_is_either_a_gate_we_explain_or_a_declared_setup` named
`nightly/guards/Install ripgrep`.

## 2. The recon that paid, and the recon that did not

Paid: reading `scripts/tests/test_explain_setup_steps.py` alongside the named test — it also went
red on the same merge's `Create disposable test database` steps in `nightly/drills` and
`nightly/schemathesis`. `git show f683d873a -- .github/workflows/nightly.yml` listed all three new
steps in one call. Not paid: guessing the base sha from the brief (fetch showed `a19870e5a`).

## 3. Decisions, and what decided them

`Install ripgrep` is `SETUP` (installs the binary the guards selftest row needs; absence is
NOT MEASURED, not a fact about the code). Pattern `\bapt-get install\b.*\bripgrep\b` in
`explain_shape_setup.py`, appended after the specific rules so order is unchanged. Both files
were at their recorded 100% budget, and `check_sizes --write` refuses raises, so split by
responsibility: generic SETUP tail -> `scripts/explain_shape_setup.py`; `ALLOWED_BLOCKING` ->
`scripts/explain_setup_prerequisites.py` with the three new prerequisite identities added.

## 4. Dead ends, with their price

One ruff/pyrefly cycle after the split (~1 min): E402 on the post-`sys.path` import and a wrapped
import losing `pyrefly: ignore[missing-import]`; importing the module is one line and both pass.

## 5. What I could not find

A way to add two rule lines without a split: budgets are ratchets and the refusal is deliberate.

## 6. Where I waited

`rederive.py` on a clean tree ran the stale `knob-proofs` wall (51.9 s, 17/17 green).

## 7. What I would delete, and what I would keep

Keep the two new modules; they are the budget's intended shape. Delete nothing here.

## 8. What I would tell the next lane, in three lines

Fetch first — `land/final5` moves. Read `test_explain_setup_steps.py` when a workflow step is
added, not only the named test. New modules mean `rederive.py` twice: once before commit for
census, once after for report/stamps.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
