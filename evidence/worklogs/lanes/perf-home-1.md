# perf-home-1 — work log

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "cat /private/tmp/tdt-briefs/perf-home-1.md /private/tmp/tdt-plans/app-performance-design-2026-12-21.md", "exit": 0, "why": "read brief and report; Home serial-paginates edition history"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest run src/routes/home/home.test.ts src/routes/home/summary.test.ts", "exit": 0, "why": "baseline green, 36 passed"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest run src/routes/home/home.test.ts src/routes/home/summary.test.ts", "exit": 1, "why": "TDD red after adding window/parallel tests: 8 failed"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest run src/routes/home/home.test.ts src/routes/home/summary.test.ts", "exit": 0, "why": "green after loader+summary change: 43 passed"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npm run check", "exit": 0, "why": "svelte-check 0 errors, 3 pre-existing warnings"}
{"t": null, "stamp": "none", "cmd": "temporary vitest probe: old vs new loader, N=10/N=400 daily and N=400 burst45, frozen clock, 3ms/API call", "exit": 0, "why": "calls/bytes/p50 down; full hash equal at N=10, visible hash equal at N=400"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 685f8aefd6a652c5be1bd22eebfbdf2b73d11fea", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=685f8aefd6a652c5be1bd22eebfbdf2b73d11fea", "exit": 0, "why": "green vacuous: changed files are .ts, outside size scopes"}
{"t": null, "stamp": "none", "cmd": "make check-sizes", "exit": 0, "why": "whole tree 0 over budget, 28 pre-existing over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=685f8aefd6a652c5be1bd22eebfbdf2b73d11fea", "exit": 143, "why": "killed after broad selection started; not claimed green"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest run home + summary tests with guard tests", "exit": 0, "why": "48 passed: status 401, account failure, later-page 401/failure, invalid row paging"}
{"t": null, "stamp": "none", "cmd": "git commit", "exit": 0, "why": "ef967faae product commit, 705324526 worklog, 9aa2dbc56 context-map"} 
```

**Wall clock:** unknown → unknown   **Commands:** 12   **Guarded seconds:** unknown
**Tip at start:** 685f8aefd   **Tip at end:** see git log -1   **Files touched:** 4

## 1. Where I started, and why there

Read the brief, report, root/frontend/backend AGENTS and the Home loader. The consumer computes
today counts in the browser timezone from the full edition list, so a server UTC count would be
wrong; the smallest fix is loader-only bounded history plus parallel first-wave reads.

## 2. The recon that paid, and the recon that did not

The timezone invariant decided the design: any local calendar day starts at most 25h before the
reader's now (offsets and 25h fall-back days), so a 48h composed_at window is conservative.
The probe showed N=400 daily drops 23→5 calls and 62910→6558 payload bytes with identical visible
state. A full `verify-changed` bought nothing before it was killed; targeted vitest and
svelte-check were faster and sharper.

## 3. Decisions, and what decided them

- Loader-only, no API parameter: public contract tiers are gated, and the openapi path is untouched.
- Stop cursor paging when a non-empty page has only valid composed_at older than now-48h; keep
  malformed/empty pages paging so existing failure and cycle semantics stay visible.
- Start /me and /status alongside the first /editions page; response fields and failure/401
  handling are unchanged.

## 4. Dead ends, with their price

- A new test mockImplementation exposed a pre-existing teardown quirk: `beforeEach(() => api.mockReset())`
  returned the mock, which Vitest invoked as teardown; fixed to a block body. Cost: a few minutes.
- `verify-changed` selected too much and was killed; not used as evidence.

## 5. What I could not find

No live stack/browser TTFB measurement was taken; the paired probe mocks API latency (3ms/call)
and measures loader wall time, so p50 is a wave proxy, not the real SvelteKit TTFB.

## 6. Where I waited

`verify-changed` ran ~139s before being killed; no other waits ≥30s.

## 7. What I would delete, and what I would keep

Delete the return value from `beforeEach` mocks (a silent teardown trap). Keep the timezone
invariant documented next to `needsOlderEditions` because it is the whole correctness argument.

## 8. What I would tell the next lane, in three lines

Measure calls and waves before touching history pagination. Derive the bounded window from the
consumer's timezone semantics, not from UTC dates. Check whether your changed suffix is in a
size scope before trusting a vacuous green.

## 9. Honest numbers

- Evidenced: N=400 daily API calls 23→5, payload 62910→6558 B, loader p50 74.59→10.22 ms (3ms/API call probe).
- Evidenced: 48 targeted tests pass; 0 svelte-check errors; 0 added comments.
- Unevidenced: real browser TTFB improvement not measured.

## 10. Tools I did not use, and why

- `explain` — not_used: brief named the checks.
- `cost` — not_used: no cost lookup needed.
- `verdict` — not_used: no merge decision.
- `lanes` — not_used: isolated worktree, files not shared.
