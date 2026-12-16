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

Done: re-derived at the rebased tip (`a2880f116`), walls refreshed and recorded (`f0f4a9710`), suite receipt
written at this tree; `make tip-audit ARGS=--require-tip` is 66/66. Handoff: the manager's blind review and
land step; no merge/push from the lane.

## Last thing that worked

`make walls-refresh` recorded all four walls at `f0f4a9710` (sabotage 43/43, parameter-proofs 17/17,
scenarios 49, parity 76) and `make land-suite` wrote the receipt; restored backend modules 13 passed,
vitest 172 files / 1714 passed, `npm run check` 0 errors / 3 warnings, `edition.e2e.ts` 19 passed.
