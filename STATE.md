# STATE — lane/demo-sample-removal-pass2

**Base:** `origin/land/final5` = `9b6d5adb5` (rebased from the lane's `8c4d8e04f`) · **Worktree:** `/tmp/wt-dsr2`
**Branch:** `lane/demo-sample-removal-pass2` (off `lane/demo-sample-removal` @ `a77b49a3e`).

## What changed

- **Blocker 1 fixed:** restored `backend/tests/fixtures/plan_demo.json` + `plan_artpaper.json` unchanged from
  `8c4d8e04f`; the three page-air/measure backend modules are 13 passed (were 8 failed, 5 passed). No other
  deleted file has a tracked reader (`SAMPLE_EDITIONS`, `beat-demo`, `_beat_demo` hit only evidence/worklogs).
- **Blocker 2 corrected:** the 11 fixture-slug Playwright specs are **107 passed, 4 failed, 1 skipped** at the tip
  and the same 4 fail at `8c4d8e04f` (compact-brief slack, page-geometry A1 cell, reader.e2e `:108` momentum and
  `:1045` Memory2); base full run 106/5/1 with `magazine-motion.e2e.ts:99` a load flake (12 passed alone).
- **Tests added:** `adapt.test.ts` direct `displayFrom` case (label, `brief.compact`, `presented_as`);
  `frontend/src/lib/layout/fixture-roundtrip.test.ts` pins the fake-api ↔ adapt mirror for every `FIXTURES` slug
  (and records the fixture-only fields the DTO cannot carry, in FOLLOWUPS). `tests/fake-api.mjs` exports the
  adapter, starts its server only as main, and carries `// @ts-nocheck`.
- **Tried and reversed:** retargeting `every story has a control` to `/papers/placed/editions/45` with `>10` gave
  0 `article.story` (the placed fixture renders `PlacedSheet`); `>0` kept with the measured reason.
- **Docs:** `evidence/e2e-triage.md` rows 12–14 provenance note; `types.ts` `paperName` example; corrected
  `evidence/worklogs/lanes/demo-sample-removal.md`; new `demo-sample-removal-pass2.md`; FOLLOWUPS rows in the
  shared workspace for the verify_changed fixture-deletion attribution gap, the stand-in mirror gaps and notices.

## Next command

Re-derive the moved pins at the rebased tip (`uv run python scripts/rederive.py`), then `make tip-audit
ARGS=--require-tip`, `check_sizes --changed BASE=9b6d5adb5`, `static_delta --base 9b6d5adb5`, the restored
backend modules + touched vitest + `npm run check` + `edition.e2e.ts`.

## Last thing that worked

`git rebase origin/land/final5` clean after skipping the two census-only commits and the old walls commit
(derived files re-derived at the new tip); vitest 172 files / 1714 passed, `npm run check` 0 errors, 3 warnings,
`edition.e2e.ts` 19 passed, the 3 backend page-air modules 13 passed.
