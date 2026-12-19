# ci-green-after-land74-1 — work log

**Base:** `origin/land/final5` @ `9c079cb3b`; worktree `/tmp/wt-cgal74`; brief `harness-local/agent-workflow/briefs/ci-green-after-land74-1.md`.

## LOG

```jsonl
{"t": "~22:05", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "gh run view 50212632331 --job 154860633555 --log; gh run view 50212632331 --job 154860633923 --log", "exit": 0, "why": "read both red CI jobs before touching the tree; e2e 1 failed, backend owner-tests exit 2, pins dirty, tip-audit dirty"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base db5085eb36505f8636ada7b316b7a92338adc1e6 --plan", "exit": 1, "why": "named the fallback: 1133 changed python files; deletion rung -> make verify-fast, frontend deletion -> make tests-fe"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=db5085eb36505f8636ada7b316b7a92338adc1e6", "exit": 2, "why": "reproduced owner-tests exit 2: vulture @60 ratchet reports 8 new findings; make returns 2 and land_check summarises only the base line"}
{"t": null, "stamp": "none", "cmd": "uv sync --locked; make docs-drift; cd frontend && npm ci --no-audit --no-fund; git status --porcelain", "exit": 0, "why": "fresh clone at 9c079cb3b: npm ci replaces the tracked frontend/node_modules symlink with a directory, leaving ' D frontend/node_modules' dirty before land-check"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4693 FAKE_API_PORT=4690 npx playwright test tests/read-path.e2e.ts --grep @smoke (dc03238a2)", "exit": 0, "why": "bisect green side: 1 passed at dc03238a2"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4793 FAKE_API_PORT=4790 npx playwright test tests/read-path.e2e.ts --grep @smoke (d40c03c0e)", "exit": 1, "why": "first red commit: .edition-fallback .desk not found; demo fixture removed in d40c03c0e without updating read-path.e2e.ts"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4593 FAKE_API_PORT=4590 npm run test:e2e:smoke", "exit": 0, "why": "12 passed after pointing read-path.e2e.ts at /papers/placed/editions/45 (the surviving fixture); read-path.e2e.ts all 3 passed too"}
{"t": null, "stamp": "none", "cmd": "make land-check BASE=db5085eb36505f8636ada7b316b7a92338adc1e6 (fresh clone at lane tip)", "exit": 1, "why": "landed fixes: static now green; owner-tests whole-suite fallback ran; tip-audit one red is the stale lander suite receipt"}
```

## Where I started, and the recon that paid

Started from the two CI job logs. The e2e failure was `.edition-fallback .desk` missing after 5 s; the backend log
showed 3 of 6 stages red and `static delta` rating 1 146 changed files. The cheap fresh-clone reproduction paid
immediately: after `uv sync --locked`, `make docs-drift` and `npm ci`, `git status --porcelain` printed
` D frontend/node_modules` — the checkout tracks a symlink to `/private/tmp/wt-ad2/frontend/node_modules`, added by
`d40c03c0e`; `.gitignore` had `node_modules/` (directories only), so a lane's `git add -A` staged the symlink and
CI's `npm ci` deleted it in git's eyes.

The e2e bisect was one command per commit after that: `dc03238a2` 1 passed, `d40c03c0e` 1 failed on the same
locator. `d40c03c0e` (demo-sample-removal-pass2) deleted `DEMO` from `FIXTURES`, while
`frontend/tests/read-path.e2e.ts` still used `/papers/demo/editions/42`; the fake API's `by-number` handler
filters `DETAILS` by `profile_id`, so SSR answered 404 and rendered the error page with no fallback. The
`page-plan-wire-1-pass3` merge was green for this flow at `dc03238a2`, so the plan split/state machine was not the cause.

## Dead ends and their price

- Read `Reader.svelte`, `ReaderFallback.svelte` and `editions.ts` looking for a JS/state-machine regression before
  bisecting; the bisect would have saved that ~10 min. The surviving fixture `placed` (edition 45) is the closest
  replacement: same paper, `My paper`, and all reader smoke flows already use it.
- Checked whether `--base` refusal caused owner-tests exit 2: no, `source=given` bypasses `stale_guess`. The
  18.2 s was the static stage's vulture ratchet; `land_check._summary` picks the last matching line
  (`verify-changed: base …`), so the summary alone hid `static red after N s`.

## What I could not find

No earlier red commit for e2e: `dc03238a2` passes and `d40c03c0e` fails, both on the built app + fake API. I could
not make `verify-changed` select a narrow test set at `BASE=db5085eb`: the deleted files make it fall back to the
whole suite by design, so the next CI push is the first place that whole-suite fallback can be read.

## Where I waited

The land-check proof ran its whole-suite owner-tests fallback in a fresh clone at the lane tip; that is the only
place this lane spent real clock time (other than the CI-shaped `npm ci`).

## The one deletion I believe in

Removing the tracked `frontend/node_modules` symlink from git (and changing the ignore pattern to
`node_modules` with no slash). A tracked machine-local link is never a dependency; it made every CI `npm ci`
dirty the checkout and broke the pins and tip-audit stages before they could judge code.

## Three lines for the next lane

- Bisect e2e before reading the reader state machine; the fixture census and `by-number` handler answer faster.
- A lane removing a fixture must grep for its URL and its named constant across `frontend/tests` and `frontend/src`.
- `git add -A` before checking `git ls-files -s` for mode 120000: a symlinked `node_modules` is invisible to a
  trailing-slash ignore rule.

## Estimates

- Fix scope: 2 defects, 4 tracked files (+ derived baseline rows), evidenced by the fresh-clone status and two
  bisect runs.
- Remaining risk: `d40c03c0e`'s lane also removed demo/quiet/limited fixtures; a grep for `/papers/(demo|quiet|limited)/`
  in tracked tests found no other stale URL, evidenced by the 12-test smoke run.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named every path and the CI logs named every failing stage.
- `make explain`: `not_used` — the red gates were read directly from their scripts (`land_check.py`, `vulture_ratchet.py`).
- `make cost`: `not_used` — no command here was near the machine budget; the long one is the required land-check fallback.
- `make verdict`: `not_used` — no merge or landing step was taken (no merge/push in this lane).
- `make lanes`: `not_used` — all edits are in this lane's own worktree; no shared path was edited.
