# STATE — lane repo-context-layers

Built and verified `docs/agent-context/` (the repo tree as a context layer): eight per-directory
`CONTEXT.md` files at layer boundaries, one index (`path = <layer>/<role>`), the three "Expired."
tombstone deletes, the red-first test, the study and the work log. Worktree `/tmp/wt-rcl`; branch
`lane/repo-context-layers`; base `origin/land/final5` = `90565a148`; no merge, no push.

## What is committed

- `3c62a59f7` — red-first test `scripts/tests/test_agent_context_layers.py` (3 failed).
- `937acbd13` — eight `CONTEXT.md` + `docs/agent-context/README.md` (3 passed; citations 0).
- `e6e2963e5` — the three tombstone deletes; census re-derived; projection §6 re-quoted.
- `00f6db87b` — work log, STATE, pyrefly-clean test; `verify-changed` green.
- `61246f021` — projection §6 re-quoted after the work log's tip-audit mention (76/34; 290 sum).
- `60889d408` — wall stamps re-read at `61246f021` (sabotage 47/47 BITE, 119.1 s).
- worklog + STATE update commit on top; **no derived pin moved by it** (see last rederive).

## Last thing that worked (final checks)

- `uv run pytest scripts/tests/test_agent_context_layers.py scripts/tests/test_projection_census.py -q`:
  **13 passed**.
- `make verify-changed BASE=90565a148`: green, 47 passed / 1 skipped, 83.1 s, peak 121 MB
  (receipt `20261217T090734-7855c4ad71`; 3 selected test files).
- `make check-sizes-changed BASE=90565a148`: 1 changed file, 0 over budget/ceiling.
- `make verify-static-delta BASE=90565a148`: PASS, 0 introduced.
- `uv run harness/bin/harness.py check --fail-on-seam --base 90565a148`: passed, 3 seam checks
  (composition pipeline, lint-imports, repository scoping).
- `uv run python scripts/rederive.py` on the clean tree: census 95, EXPECTED 171, reachable
  303/9/1/2, report unchanged; 0 of 4 walls stale after `60889d408`.
- `make tip-audit ARGS=--require-tip`: **69/70**, the one red is `suite green at this tree`
  (the lander's land-suite receipt; a lane does not run `make land-suite`).
- `make log-lint`: exit 1 from **30 pre-existing red tracked logs at the base**; this lane's
  `repo-context-layers.md` is not named (0 matches; its LOG block has 19 rows, includes `lane start`).

## Next command

None for this lane: ready for review/landing by the queue owner. Deferred work (split
`services/`/`curated/`, rename lie-named `composition/` files, `make where PATH=…`, `evidence/`
context) waits until the land queue drains.
