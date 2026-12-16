# STATE — lane legacy-composer-s2-frontend

**Lane:** `lane/legacy-composer-s2-frontend` (worktree `/tmp/wt-lc2f`), branched off `origin/land/final5` = `8c4d8e04f`.
**Brief:** `harness-local/agent-workflow/briefs/legacy-composer-s2-frontend.md` (S2 frontend half of ADR-0088 am.09).

**Next command:** none in this lane — it is committed, unmerged and unpushed. The lander rebases and re-derives.

## What exists (done)

- **Deleted, whole (10 files, 2 492 lines):** `frontend/src/lib/paper/layout.ts` (748),
  `layout.test.ts` (899), `lib/paper/summary.ts` (169) + `summary.test.ts` (111),
  `lib/paper/coverage.ts` (125) + `coverage.test.ts` (90), `lib/paper/rank.parity.test.ts` (45),
  `lib/settings/SourceLookMenu.svelte` (155) + `source-look-menu.render.test.ts` (85),
  `routes/sources/look-menu.e2e.ts` (65).
- **Cut out of living files (591 lines):** `routes/sources/+page.server.ts` (the
  `GET /v1/profiles/{id}/layout` read, `appearancesBySource`, the `appearances` field and the
  `blockLook` PUT action — 132 lines), `routes/sources/+page.svelte` (the look menu, 16),
  `lib/paper/types.ts` (`PaperOverview.appearances`, 4), `tests/fake-api.mjs` (`/layout` route +
  fixture, the draft-layout `/editions/preview` stand-in, `deadKeys`, `presets`, `paperLayouts` — 280).
- **Tests re-pointed:** `routes/sources/page.server.test.ts` (new test: the load reads no `/layout` and
  `actions` has no `blockLook`; red before the fix, green after),
  `routes/sources/render.test.ts` and `lib/settings/source-card.render.test.ts` (drop the `appearances`
  prop).
- **Kept:** `frontend/src/lib/layout/**` (ADR-0160 reader page model — imported by `lib/reader/**` and
  `lib/curated/**`, never by `lib/paper/layout.ts`), `lib/settingsV5/**` + `routes/papers/[slug]/settings`
  (ADR-0126 curated settings; no `/layout`), the source settings/setup cards, `lib/paper/types.ts`
  `editionRows`, `lib/paper/sources.ts`, `SourceManager.svelte`, `tests/fake-api.mjs` `__layout-reset`.
- **Maintained:** `scripts/size_budgets.json` (dead `SourceLookMenu.svelte` row pruned; sources page
  shrink recorded 224→208), `docs/concepts.md` regenerated (1160→1159 shared, 2601 names),
  `evidence/projection/census.json` (tip-audit 56→55, docs 3→2), `scripts/tip_stamps.json`
  (parameter-proofs + scenarios re-read green at `5d262cae7`).

## Open question / handoff

- `frontend/src/lib/api/generated/client.ts` still names `/v1/profiles/{profile_id}/layout` and
  `/v1/sources/tag-dry-run` at this branch's base. It is generated from `openapi.json`, and the sibling
  lane `lane/legacy-composer-s2-backend` (`859b0e5ae`) already regenerates both files — this lane
  leaves them untouched so the two lanes do not conflict.
