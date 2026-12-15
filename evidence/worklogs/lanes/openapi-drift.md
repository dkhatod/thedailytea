# openapi-drift — work log

**Wall clock:** 2026-12-15T03:04:00-05:00 → 2026-12-15T03:18:00-05:00   **Commands:** 44   **Guarded seconds:** all under 30 s (warm npx cache, one 1-file pytest, static_delta 4 s)
**Tip at start:** 49db40b0c   **Tip at end:** 36e92b3fc +2   **Files touched:** 5 (2 generated artefacts, 1 exporter, 1 test, this log)

## LOG

```jsonl
{"t": "2026-12-15T03:13:17-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~03:05", "stamp": "observed", "cmd": "git worktree list", "exit": 0, "why": "the brief said read it first; /tmp/wt-od absent, lane/openapi-drift absent"}
{"t": "~03:06", "stamp": "observed", "cmd": "gh pr checks 129", "exit": 0, "why": "one real red: backend 40s; every other job pass. The brief was right about which"}
{"t": "~03:07", "stamp": "observed", "cmd": "gh run view 49493473581 --log-failed", "exit": 0, "why": "first failing step is 'OpenAPI/client drift (regenerate, fail on diff; §10)'; make docs-drift, git diff --exit-code, exit 2"}
{"t": "~03:08", "stamp": "observed", "cmd": "grep diff --git /tmp/od-failed.log", "exit": 0, "why": "TWO artefacts stale, not one: openapi.json and frontend/.../client.ts"}
{"t": "~03:09", "stamp": "observed", "cmd": "git coworktree add -b lane/openapi-drift /tmp/wt-od land/final5", "exit": 0, "why": "lane at the failing commit, node_modules/.env/harness-local shared"}
{"t": "~03:10", "stamp": "observed", "cmd": "make lane-start LANE=openapi-drift && git commit", "exit": 0, "why": "stub in history before the first probe (ec8bacbb4)"}
{"t": "~03:11", "stamp": "observed", "cmd": "git log -S'TableRow' -- backend/app", "exit": 0, "why": "68b5dd6ea (10 Dec) changed the curated block schema and touched neither artefact — the cause, named"}
{"t": "~03:12", "stamp": "observed", "cmd": "uv run python backend/app/export_openapi.py", "exit": 0, "why": "byte-identical to CI's hunk (index 26af59ad→081f5e14): regeneration is deterministic, the committed file was stale"}
{"t": "~03:12", "stamp": "observed", "cmd": "npx -y openapi-typescript@7.13.0 ../openapi.json -o src/lib/api/generated/client.ts", "exit": 0, "why": "index 0472a333→22061930, the same pair of hashes CI printed"}
{"t": "~03:13", "stamp": "observed", "cmd": "pytest backend/tests/test_openapi_artefact_is_fresh.py (artefact reverted to HEAD)", "exit": 1, "why": "RED first: divider/table, TableRow, header/rows — the failure names the fix"}
{"t": "~03:13", "stamp": "observed", "cmd": "pytest ... (rejected: 'names no assertion')", "exit": 1, "why": "the repo guardrail refused my if/raise test. It was right; assert == is shorter AND proves more"}
{"t": "~03:14", "stamp": "observed", "cmd": "pytest test_openapi_artefact_is_fresh + test_openapi_edition_fields", "exit": 0, "why": "GREEN: 6 passed; the harness.toml seam check for openapi.json included"}
{"t": "~03:14", "stamp": "observed", "cmd": "cd frontend && npm run check", "exit": 0, "why": "neighbour check: the fresh client compiles, 0 errors 3 pre-existing warnings — the new union members break no exhaustive match"}
{"t": "~03:15", "stamp": "observed", "cmd": "static_delta.py --base land/final5", "exit": 0, "why": "PASS, 0 introduced (82 pyrefly reds pre-exist on the base; sizes 0 introduced)"}
{"t": "~03:15", "stamp": "observed", "cmd": "git commit (4 paths, explicit)", "exit": 0, "why": "36e92b3fc: the pair + the exporter's build_spec/render + the test"}
{"t": "~03:16", "stamp": "observed", "cmd": "make docs-drift", "exit": 0, "why": "the CI step itself, green on a clean tree; git status empty after — regeneration is a byte-identical no-op"}
```

## 1. Where I started, and why there

The release PR's one real red, not the whole job. `gh pr checks 129` → `backend`;
`--log-failed` → the FIRST failing step, `make docs-drift`. I ran only the
commands that step runs (`docs-openapi`, then `git diff --exit-code openapi.json
frontend/src/lib/api/generated`) and never a broader suite.

## 2. The recon that paid, and the recon that did not

Paid: `git log -S'TableRow'` and `git log -- openapi.json`. The second shows
`63bd09b2c fix(openapi): the Kind enum gained "material", and the pair is
regenerated together` — the same repair, one enum earlier, on 14 Dec. The pair
went stale again one commit-class later.

Did not pay: reading the whole CI log. The failure is lines 22–97 of 29 768 B;
everything after is the visibility gate reporting a consequence.

## 3. Decisions, and what decided them

Which side was wrong: **the code is right, the artefacts are stale.**
`harness/harness.toml` `[[doc_triggers.rule]] paths = ["backend/app/api/",
"openapi.json"] tier = "auto"` — regenerate and commit, no ADR. Evidence:
regeneration reproduces CI's diff byte for byte (same blob hashes), the feature
commit `68b5dd6ea` carries its own test (`test_tables_pipeline.py`), and the
schema's new members are described, not accidental.

The pin: a test was the only local gate that needs no network. `docs-drift` cannot
be a `verify-static` line without making the static gate depend on the npm
registry — CI already wraps it in `timeout 240` and turns a timeout into its own
`::error`, which is that dependency's receipt.

## 4. Dead ends, with their price

- `make docs-drift` red *after* regenerating in the working tree: it diffs against
  HEAD, so it is a clean-checkout check. One wasted run to learn it.
- My first test used `if committed == fresh: return` + `raise`: the suite's
  "names no assertion" guardrail refused it. The guardrail was right and cost one
  run; `assert committed == fresh, report` is both shorter and provable.

## 5. What I could not find

No local gate for the *client* half. `openapi-typescript` is fetched by `npx` at
run time and is not in `frontend/package.json`, so nothing local regenerates
`client.ts` offline. Closing it is a dependency change (needs approval), not a
lane edit.

## 6. Where I waited

Nowhere. 14 min wall clock, all of it build.

## 7. What I would delete, and what I would keep

Delete: nothing here. Keep: `docs-drift`'s shape (regenerate, diff, fail) — it
found this in 40 s with a one-line message, which is why it is worth a local twin.

## 8. What I would tell the next lane, in three lines

1. `git log -S'TableRow' -- backend/app` names the commit that forgot the
   artefacts; usually the message says "feat" and the diff touches no `.json`.
2. Regenerate **both**, then `make docs-drift` must be run on a *committed* tree —
   it diffs against HEAD.
3. When `backend` is red, read the first `##[error]` in `--log-failed`, never the
   annotation: the annotation you see is the visibility gate naming a skip.

## 10. Tools I did not use, and why

- `make find` — not_needed: the failing step named the two artefacts, and `gh run view --log-failed` named the step.
- `make explain` — not_needed: `scripts/explain_gates.py` already documents docs-drift's provenance; I read the Makefile target itself instead.
- `make cost` — not_needed: one 1-file pytest and one `static_delta`; the numbers are in the header.
- `make verdict` — not_run: the manager reads the exit, not my page.
- `make lanes` — not_needed: this lane owns two generated files and one test; nothing to claim.
