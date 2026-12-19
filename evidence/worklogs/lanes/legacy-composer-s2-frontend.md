# legacy-composer-s2-frontend — work log

**Wall clock:** 2026-12-16T15:23:28-05:00 → (open)   **Tip at start:** 8c4d8e04f
**Brief:** `harness-local/agent-workflow/briefs/legacy-composer-s2-frontend.md` (S2 frontend, ADR-0088 am.09).

## LOG

```jsonl
{"t": "2026-12-16T15:23:28-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T15:23:28-05:00", "stamp": "observed", "cmd": "make lane-start LANE=legacy-composer-s2-frontend", "exit": 0, "why": "the harness's first verb; opened the log and sidecar"}
{"t": "~15:24", "stamp": "derived", "cmd": "npx vitest run src/routes/sources/page.server.test.ts (with the new no-/layout test)", "exit": 1, "why": "red first: the load read /v1/profiles/paper-1/layout and actions had blockLook"}
{"t": "15:25", "stamp": "observed", "cmd": "npx vitest run src/routes/sources/page.server.test.ts src/routes/sources/render.test.ts src/lib/settings/source-card.render.test.ts", "exit": 0, "why": "40 passed after the rewire"}
{"t": "15:25", "stamp": "observed", "cmd": "npx vitest run (whole frontend unit suite)", "exit": 0, "why": "166 files / 1630 tests passed in 4.22 s"}
{"t": "~15:25", "stamp": "derived", "cmd": "npm run check", "exit": 0, "why": "svelte-check 0 errors, 3 warnings in two untouched files (Picture, PagePlanView)"}
{"t": "15:26", "stamp": "observed", "cmd": "make verify-changed BASE=8c4d8e04f", "exit": 0, "why": "fell back to the whole suite on a frontend deletion; 11 @smoke passed, whole suite green, 33.7 s"}
{"t": "~15:27", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 8c4d8e04f", "exit": 0, "why": "1 changed file checked, 0 over budget (+page.svelte 208/224)"}
{"t": "~15:27", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 8c4d8e04f", "exit": 0, "why": "PASS — ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing"}
{"t": "~15:30", "stamp": "derived", "cmd": "make walls-refresh", "exit": 0, "why": "docs/concepts.md and scripts/size_budgets.json are derived wall inputs: parameter-proofs (50.2 s) and scenarios (5.2 s) re-read green at d60938246, 56 s total"}
{"t": "~15:33", "stamp": "derived", "cmd": "make verify-docs BASE=8c4d8e04f", "exit": 1, "why": "harness.py scrub names 4 pre-existing /Users/dkat home paths in old worklogs and test_arm_trace.py, none mine; the other steps run by hand were green (`concepts.py` needed one more --write)"}
{"t": "~15:34", "stamp": "derived", "cmd": "uv run python scripts/concepts.py --write (second pass)", "exit": 0, "why": "the first pass still carried the SourceLookMenu row: the concept index cache had not settled; 1160->1159 shared, 2601 names"}
{"t": "~15:35", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (background)", "exit": 0, "why": "report unchanged; walls re-read at 5d262cae7 (parameter-proofs 46.8 s, scenarios 4.1 s); every pin matches"}
{"t": "~15:37", "stamp": "derived", "cmd": "npx playwright test src/routes/sources/settings.e2e.ts tags.e2e.ts add-menu.e2e.ts generate.e2e.ts src/routes/papers/settings.v5.e2e.ts", "exit": 1, "why": "31 passed, 8 failed; the same 8 fail on a clean base worktree at 8c4d8e04f (/tmp/wt-lcbase, same command, same 31/8), so pre-existing"}
```

## 1. Where I started, and why there

At the caller: `frontend/src/routes/sources/+page.server.ts` (the `/sources` and `/papers/[slug]/sources`
handler) read `GET /v1/profiles/{id}/layout` on every load and exposed a `blockLook` action that PUT it
back. Its only UI was `SourceLookMenu.svelte`, rendered beside the source settings card in
`routes/sources/+page.svelte`. `lib/paper/layout.ts` (748 lines) was the model, the form merger
(`applyLayoutForm`), the choices tables and `appearancesOf`/`setBlockLook`.

## 2. The recon that paid, and the recon that did not

Paid: grepping *the exports* of `lib/paper/layout.ts` across `frontend/src` and `frontend/tests` (not the
filename). It surfaced three consumers the brief did not name: `lib/paper/summary.ts` (169),
`lib/paper/coverage.ts` (125) and `rank.parity.test.ts` (45). Each imports `Section`/`Block`/`RANK_CHOICES`
from `layout.ts` and *nothing in the tree imports them but their own tests* — orphans left by the v5
settings cutover. Deleting `layout.ts` without them would not compile; keeping them would keep a dead
settings helper. Deleted (490 lines + 3 specs).

Paid: reading the sibling lane's diff (`lane/legacy-composer-s2-backend` @ `859b0e5ae`). Its
`openapi.json` diff removes exactly two paths: `/v1/sources/tag-dry-run` and
`/v1/profiles/{profile_id}/layout`, and it already regenerated `frontend/src/lib/api/generated/client.ts`
(536 lines). So this lane leaves `openapi.json` + the generated client alone — no conflict, and no
hand-edit of a generated file.

Did not pay: a repo-wide `grep -rl` from the clone root (no `--include`, no excludes) — it walked
`node_modules` and died at the 600 s tool cap. Ten minutes bought a timeout. Every later grep was scoped
to `frontend/src`, `frontend/tests`, `docs/`, `scripts/`, `harness/`.

## 3. Decisions, and what decided them

- **Delete, do not deprecate.** Owner ruling (16 Dec): legacy is deleted, no compat. `layout.ts`,
  `SourceLookMenu.svelte` and `look-menu.e2e.ts` are gone whole; no `blockLook` shim answers 404.
- **The reader layout is not this layout.** `frontend/src/lib/layout/**` (ADR-0160 reader page model:
  `EditionPage`, `page.ts`, `types.ts`, `adapt.ts`, …) is imported by `lib/reader/**` and `lib/curated/**`
  and never imported `lib/paper/layout.ts`. Untouched. Same for `lib/settingsV5/**` and the v5 settings
  route (ADR-0126): it reads `/schedule`, `/library/sources`, `/memory`, `/desks` — no `/layout`.
- **`tests/fake-api.mjs` mirrors the API.** Its `/v1/profiles/{id}/layout` route, `/editions/preview`
  draft stand-in (`previewEdition`, 130 lines), `deadKeys`, `paperLayout`, `legacyLayout`, `presets` and
  `paperLayouts` had no remaining caller once the sources load stopped reading a layout (the preview
  endpoint's only caller in the repo was the deleted draft editor — `openapi.json` still had the path but
  no frontend code called it). `__layout-reset` stays: three living specs use it to reset schedules and
  the v5 paper, and its name is a test seam, not product surface.
- **`editorRows`/`editionRows` stay.** The brief named backend `edition_rows.py`; the frontend
  `editionRows` is a shapes helper for `GET /editions` used by `home/+page.server.ts`.
- **`scripts/size_budgets.json`:** pruned the dead `SourceLookMenu.svelte` row (a recorded budget key
  must name a file — `check_sizes_paths.refuse_dead_budget_keys`) and recorded the sources page shrink
  224→208 with `--write`, filtered to that one path.
- **`docs/concepts.md`:** regenerated (`scripts/concepts.py --write`); the first write still carried the
  `SourceLookMenu` row because the concept index cache had not settled — a second `--write` dropped it
  (1160→1159 shared, 2602→2601). Census `tip-audit` then moved 56→55 (docs 3→2), and at the final
  commit re-derive moved it again 55→57 (docs 3, records 20: the worklog and the regenerated concepts row
  name the audit) — pinned in `7134d7223`, where re-derive then reports every pin matching.

## 4. Dead ends, with their price

- The repo-wide `grep -rl` described above: ~600 s, killed at the cap, nothing learned.
- `make verify-docs BASE=8c4d8e04f`: its `harness.py scrub` step exits 1 on four pre-existing
  `/Users/dkat/...` home paths in three old lane worklogs and `scripts/tests/test_arm_trace.py` — none in
  this diff. The remaining steps run by hand: doc-citations, adr-index, harness-docs, vocab all green;
  `concepts.py` green after the second write.
- `scripts/rederive.py` in the foreground hit the 300 s tool cap once: on a clean tree it calls
  `tip_stamps.refresh`, which ran the two stale walls (parameter-proofs 163 s last read). Run it in the
  background or after `make walls-refresh`.
- The first Playwright run (`j19`, 52 s) failed 16 cases because `make verify-changed` was building and
  serving its own preview from the *same* worktree's build output at the same minute. Serialised, rerun.
- The serialised Playwright run still has 8 reds (`settings.v5.e2e.ts` 23/81/100, `add-menu.e2e.ts`
  12/32/57, `settings.e2e.ts` 174, `tags.e2e.ts` 85). A clean base worktree at `8c4d8e04f` with the same
  command (/tmp/wt-lcbase, now removed) fails the identical 8: 31 passed, 8 failed on both. None is in
  the CI `@smoke` set, which passed 11/11 under `verify-changed`.

## 5. What I could not find

- No layout-editor *route* left in the frontend: the only writer of the legacy layout was the
  `blockLook` action on `/sources` plus the deleted `applyLayoutForm` (its own tests in
  `layout.test.ts` were its only caller). Nothing in `docs/` (ADR/history excluded) described the look
  menu as live except the generated `docs/concepts.md` row.

## 6. Where I waited

On the Playwright webServer build (npm run build + preview), on `make parameter-proofs` inside
`walls-refresh` (50.2 s measured), and on `scripts/rederive.py` (report/stamps need a clean tree).

## 7. What I would delete, and what I would keep

I believe in deleting `lib/paper/summary.ts` and `lib/paper/coverage.ts`: both describe the *draft layout*
in a reader's words and both were already orphaned — keeping them would have forced a new owner for
`Section`/`Block` types to serve zero callers. Kept: `lib/paper/types.ts` `editionRows`,
`lib/paper/sources.ts`, `SourceManager.svelte`, `lib/settings/**` cards, `lib/settingsV5/**`, the v5
settings route, `lib/layout/**` (reader), `tests/fake-api.mjs` `__layout-reset`.

## 8. What I would tell the next lane, in three lines

1. `frontend/src/lib/api/generated/client.ts` still names `/layout` and `tag-dry-run` at this branch's
   base; the backend S2 lane regenerates it — do not hand-edit it in a frontend lane.
2. Never run Playwright in a worktree while `verify-changed`/`verify-full` is building there: one build
   directory, two servers, 16 false reds.
3. `scripts/concepts.py --write` can need a second run after deletions (the index cache lags); run the
   bare check afterwards, and re-run `rederive` if the count moved.

## 10. Tools I did not use, and why

- `make find` — `not_known`: I grepped the clone for the endpoints and the exported names instead of
  asking the concept index; the index would have named `SourceLookMenu` and the summary/coverage orphans
  in one call (`make find TERM=appearancesOf`).
- `make explain` — `not_needed`: no gate went red; `svelte-check`, vitest and `check_sizes` printed their
  own verdicts.
- `make cost` — `not_used`: the heaviest command was the whole vitest suite at 4.2 s and a 52 s
  Playwright run; no memory cap needed.
- `make verdict` — `not_run`: the brief's checks list names `verify-changed`, sizes, static delta,
  rederive, tip-audit; no lake run backs a `verdict` here.
- `make lanes` — `not_run`: single lane, no shared tracked file claimed; `STATE.md` is the one file a
  landing rewrites and the lander re-derives it.
