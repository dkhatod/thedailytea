# dead-code-prune-1 — zero-reference deletion lane

Started: `origin/land/final5` = `8c4d8e04f`; worktree `/tmp/wt-dcp1`; branch `lane/dead-code-prune-1`.
Probe: `git grep -nw <name>` across the whole tracked tree (minus `harness-local/`), AST/importers
for each touched module, dynamic-site grep (FastAPI routes, worker registry, plugin entry points,
SQLAlchemy, pydantic, getattr/argv/importlib/templates, SvelteKits), `git log -S <name>`, docs/ADR
history, vulture @60/@100. Every deleted candidate returned zero outside its own definition
(`run_once` had 4 hits only in `scripts/flake_hunt.py`'s unrelated local function and its test).

What paid: re-probing with `git grep -nw` at base instead of trusting the study's line numbers;
`uv run vulture @60` diffed against `backend/vulture_baseline.txt` caught one cascade vulture
had not listed (`SessionRepository.revoke` became test-only after deleting `revoke_session_by_id`).
Regenerating the baseline from the same command and diffing sets proved 23 gone / 0 new.
What did not: trusting the brief's `MoreLineRequest` docstring claim — the module's `also_items`
is only imported by `tests/test_curated_stories_phase2.py` (test-only, listed not deleted).
Dead end: `scripts/flake_hunt.py:run_once` is a different function; `scripts/migrate.py` imports
`assert_direct_connection`, not `Database.direct_connection`.

Could not find: any runtime reader of `request.state.audit_user` (34 writes, 0 reads anywhere);
`request: Request` parameters remain (scope was the writes) and are now unused in 6 route modules —
a follow-up candidate, not deleted here.

Waited: `verify-changed` ran 642 s in the background while frontend/static checks ran. Its
backend half (`make tests` over 217 selected files, serial, default TIMEOUT=600) hit the guard at
602.8 s (exit 2) — the 217-file selection includes slow suites (`test_curated_stories_phase2`
alone is 224 s at base). Re-ran the same selection with `-m 'not slow' -n auto --dist loadfile`
(verify-fast's suite args): 1438 passed, 47 skipped in 230.4 s. Frontend fallback was green in the
same run: 171 files / 1708 vitest tests + 11 e2e smoke. Slow owning test
`test_the_live_day_prints_member_lines_with_keys_and_no_repeat` fails identically at base
`8c4d8e04f` (live-2026-11-16-desks/a4 prints no ALSO lines) — pre-existing, not this diff.

One deletion I believe in: `request.state.audit_user` (34 rows) — a name nothing reads, only the
vulture baseline ever named it. Also `SessionRepository.revoke` + its two tests: after the service
wrapper went, only its own tests referenced it.

Next lane: (1) `also_items` in `story_also.py` is test-only (app never imports `story_also`),
decide keep-as-tested-api or delete with its two tests; (2) dead `request: Request` params in
`api/v1/{item_versions,notebook_prefs,notes,paper_library,reader,reads}.py`; (3) `FELL_BACK` and
`disable_user` remain baseline-only rows.

Estimates: `evidenced` — 23 baseline rows removed in 459-row baseline (vulture @60 run); backend
app −211/+6 lines, frontend −116/+1 across 14 exports; `unevidenced` — runtime reader count for
`audit_user` beyond git grep (lake `route_owners` is empty, so a zero is not measured there).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T15:24:54-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -nw <name>", "why": "probe across the whole tracked tree minus harness-local; every deleted candidate returned zero outside its own definition"}
```
