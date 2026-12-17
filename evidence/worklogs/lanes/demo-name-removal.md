# demo-name-removal — work log

**Wall clock:** 2026-12-16T14:27:11-05:00 → 14:33 (≈6 min)   **Commands:** 1 logged + 35 reported   **Guarded seconds:** unknown
**Tip at start:** 8c4d8e04f   **Tip at end:** code `4d61505e7` · elision `5f0f669dc` (this header commit follows)   **Files touched:** 7 code/doc files + `STATE.md` + this worklog

## LOG

```jsonl
{"t": "2026-12-16T14:27:11-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git grep -n -i -E \"<demo name>|sample edition|sample_editions|demo paper|demo study|beat_demo|sample-edition|sample_edition\" -- .", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 299545c36 HEAD", "exit": 1, "why": "premise check"}
{"t": null, "stamp": "none", "cmd": "git ls-files | grep -i -E \"beat_demo|demo|sample\"", "exit": 0, "why": "leftover sweep"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run src/lib/layout/EditionPage.render.test.ts", "exit": 0, "why": "baseline"}
{"t": null, "stamp": "none", "cmd": "npm run check", "exit": 0, "why": "baseline"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run src/lib/layout/EditionPage.render.test.ts  (after fixtures.ts only)", "exit": 1, "why": "red"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run src/lib/layout/EditionPage.render.test.ts  (after all 5)", "exit": 0, "why": "green"}
{"t": null, "stamp": "none", "cmd": "npm run check", "exit": 0, "why": "green"}
{"t": "2026-12-16T14:28:06-05:00", "stamp": "observed", "cmd": "git commit -q -m \"chore(fixtures): the demo paper name is 'My paper' ...\"", "exit": 0, "why": "commit"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8c4d8e04f", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=8c4d8e04f", "exit": 0, "why": "gate"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=8c4d8e04f", "exit": 0, "why": "gate"}
```

## 1. Where I started, and why there

Brief premise checked first: the demo paper name appears in exactly 5 tracked places at `origin/land/final5` = `8c4d8e04f`
(`git grep -n -i` for it on `origin/land/final5` → 5 lines), same file:line as the brief named. **The brief's context
sentence was false:** `299545c36 demo: the sample edition is gone…` is not an ancestor of `8c4d8e04f`
(`git merge-base --is-ancestor 299545c36 HEAD` → exit 1). The sample editions are still live on this tree:
`SAMPLE_EDITIONS=1` in three playwright configs, `frontend/src/lib/server/editions.ts` serving `fixtures.ts`
DEMO/QUIET/LIMITED (`demo`, `quiet`, `limited` slugs), `edition.e2e.ts` hitting `/papers/demo/editions/42`.
They are referenced by tests and configs, so they are not "unreferenced demo-study artefacts" and were left alone.

## 2. The recon that paid, and the recon that did not

- `git grep` for the brief's five patterns → 30 lines total, small enough to read whole; paid.
- `git merge-base --is-ancestor 299545c36 HEAD` → showed the sample-edition demo was never removed here; stopped me
  from "finishing" a deletion that had not happened, i.e. from deleting referenced fixtures.
- `git grep -l basename` per candidate file (77 raw files with "demo") → separated referenced (DemoPaper.svelte,
  quiet.html) from 0-reference images; paid.
- A `git show --stat fc797cc58 | grep` dumped a 644 KB single-line JSON (`plan_demo.json`) into the terminal: ~1.7 MB
  of output for one question. Not paid; use `--stat --format` without matching content next time.
- `git grep -n -E ... -- frontend` with `-r` accidentally matched node_modules; avoid plain grep -r in this repo.

## 3. Decisions, and what decided them

- **Name: `My paper`.** `types.ts:456` says `paperName` is `profiles.name`, and the backend creates a new reader's
  profile with `DEFAULT_PAPER_NAME = "My paper"` (`backend/app/core/papers.py:12`). `The Daily Tea` is also the
  toolbar wordmark on the same page (`EditionPage.render.test.ts:34`), so `toContain("The Daily Tea")` would pass on
  the wordmark and pin nothing; `My paper` appears nowhere else in the rendered fixture page (`git grep "My paper"
  -- frontend` → 0 before the change). Cost to reverse: one string in 5 lines.
- **Deleted:** `docs/images/first-edition-demo.png`, `docs/images/first-edition-fast-demo.png` — tracked, 0
  references in any tracked file (`git grep -l basename` → none; no ADR names them), added by `0353721ab
  "Make first edition available for a visual demo"`. They were the only 2 files under `docs/images/`.
- **Listed, not deleted:** `backend/_beat_demo.py` (one-off curated beat composer script; its only mention is
  `scripts/check_sizes.py:93` EXEMPT, not a use; it writes `beat-demo.json`), `frontend/src/lib/curated/fixtures/
  beat-demo.json` (its output, referenced only by that script), `backend/tests/fixtures/plan_demo.json` +
  `plan_artpaper.json` (0 references, 644 KB and smaller snapshots added by `09b6accfd` "State the air rule as a
  falsifier" — the measured `demo paper` / `art paper` plans behind ADR-0127 prose). Ambiguous whether "old demo
  study" or ADR evidence; manager decides.
- **No literal in tracked files.** The old demo name is elided in this worklog and in `STATE.md` (the LOG row shows
  `<demo name>`): `git grep -i` for it at the tip must be 0 lines, and a worklog quoting it would trip the next
  lane's own leftover sweep.
- **Untracked `harness-local/` left untouched:** `studies/` (`build_real_material_target.py`, `build_v3_iteration.py`,
  `build_variant_two.py`, `evidence-v3/`, `immersive-reading/`, `real-material-target*.html`, `room-instrument/`,
  `room-light/`), `settings-kept/`, `settings-letter/`, `settings-studio/`, plus the one remaining untracked
  old demo name in `harness-local/agent-workflow/archive/2026-11/edition-locator-scope-plan.md:44`.

## 4. Dead ends, with their price

- Believed the brief's context that the sample-edition demo was already deleted → 1 command (`merge-base`) to refute;
  if I had not checked, step 2 could have deleted live fixtures and their 24 e2e tests.
- Tried `git add docs/images` after `git rm` → fatal pathspec, 1 command, 1 s.
- One edit to `edition.e2e.ts` failed on an exact-match because of a blank line between tests; fixed by anchoring on
  the preceding line, 2 commands, ~5 s.

## 5. What I could not find

No tracked "demo study" document exists on this tree: `git ls-files docs/studies` is empty, `git grep -i "demo study"`
→ 0 hits, and `git ls-files` has no directory named study/demo other than the fixtures listed above. What a tool
would have to print: which *unreferenced* tracked file is the "demo study" the owner ruling names, or that the study
lives only in untracked `harness-local/agent-workflow/studies/` (it does not by name). Stopped after 3 spellings.

## 6. Where I waited

None ≥ 30 s. `make verify-changed` 20.8 s total (static 6.0 s + tests 11.6 s incl. 24 Playwright e2e in 9.3 s);
`npm run check` 5.6 s; `npx vitest` 0.5 s.

## 7. What I would delete, and what I would keep

- **Delete:** `docs/images/first-edition-demo.png` + `first-edition-fast-demo.png` — done; two 524 KB/60 KB binaries
  with zero referrers, history-only screenshots that nothing opens.
- **Keep:** `frontend/src/lib/auth/DemoPaper.svelte` — the name says demo, but it is the live blurred paper behind
  the auth card (`AuthScene.svelte`, `scripts/size_budgets.json`).

## 8. What I would tell the next lane, in three lines

- `299545c36` is not an ancestor of `land/final5`; `SAMPLE_EDITIONS=1` + `fixtures.ts` DEMO/QUIET/LIMITED are live
  and tested — do not delete them without rewriting `edition.e2e.ts`, `editions.test.ts`, and three playwright configs.
- Pick `My paper` (backend `DEFAULT_PAPER_NAME`, what `profiles.name` holds), never `The Daily Tea`, or the render
  test's `toContain` passes on the wordmark.
- `check_sizes --changed BASE` is vacuously green here because SCOPES covers `.py`/`.svelte` and this lane touched
  `.ts` + 2 PNGs; quote the numbers, not the word green.

## 9. Honest numbers

- Time from lane start to first commit: ~55 s of clock (14:27:11 → 14:28:06, observed). Evidence: commit `4d61505e7`.
- Recoverable cost avoided by reading before deleting: 24 e2e tests (evidenced: verify-changed ran them, 24 passed, 9.3 s).
- 77 raw "demo" file hits narrowed to 2 deletions + 4 listed, in 4 greps (evidenced by commands above);
  seconds saved vs reading them all: unevidenced.

## 10. Tools I did not use, and why

- `make brief-check` — not_run (the brief's premises are prose, no `| premise | command |` table; I checked the two
  checkable ones by hand).
- `make cost` — not_needed (everything here is < 25 s; no suite was started).
- `make explain` — not_used (no red gate needed explaining: the brief named the failing assertion and its fix, and the
  lane's own red test was diagnosed from its diff).
- `make find` — not_used (the five places and the leftover patterns were named by the brief; `git grep` answered).
- `make lanes` — not_used (single-lane worktree off a brief that named the five files; `git grep` for the old name was
  the sweep, not a contention check).
- `make verify-fast` / `verify-full` — not_run (forbidden in a lane; baseline was green at `8c4d8e04f`).
- `make verdict` — not_run (no lake run for this lane's tiny change; not asked by the brief).

## 11. Pass 2 — blocker closed, rebased on the floor, three followups

Continuation lane `lane/demo-name-removal-pass2` (worktree `/tmp/wt-demo2`), rebased onto the floor
`origin/land/final5` = `0aab0be8e`; only `STATE.md` conflicted (took the lane's version at the first applied
commit) and the rename was not redone (rebased shas: `0b4dfa90b` fixtures, `f10584eb0` worklog, `c66203e8a`
elision, `e25a2a3d9` header clock, `8c8a9c666` this §10 fix, `a33d9c240` adapt default, `77040b555` h1
assertion, `69282e59f` docs).

- **Blocker (`reviews/demo-name-removal.json`):** `make log-lint` at `d779501bd` exited 2:
  `demo-name-removal.md: §10 names no row for make explain, make lanes`. Fixed by adding both rows above as
  `not_used` — the log shows the lane knew the kit (`make find`/`cost`/`verdict` rows) and chose `git grep`, so
  `not_known` would be false. STATE's "not among them" quoted the separate `## LOG` red list (22) as if it were
  the §10 census. Measured at `69282e59f`: §10 enforced 51 tracked logs, 31 red, `demo-name-removal.md` **not
  named** (it was 48 / 29 with the log named at `d779501bd`); kit-verb coverage 20 of 23 blocks; `## LOG`
  enforced 53 tracked, 24 red, not named either.
- **Followup taken — frontend fallback:** `frontend/src/lib/layout/adapt.ts:38 DEFAULT_PAPER_NAME` "The Daily
  Tea" → "My paper" (backend `backend/app/core/papers.py:12`), so an API-served edition no longer renders an h1
  equal to the toolbar wordmark; `adapt.test.ts:65` and `edition.api.e2e.ts:21` updated with it. Red-first:
  `adapt.test.ts` expecting 'My paper' → 1 failed | 32 passed (33); after the constant, 33 passed; Playwright
  35 passed (24 `edition.e2e.ts` + 11 `edition.api.e2e.ts`, 12.7 s).
- **Followup taken — h1 scope:** `EditionPage.render.test.ts:30` is now
  `/<h1[^>]*>\s*My paper\s*<\/h1>/` instead of a page-wide `toContain`; 67 vitest passed.
- **Followup taken — docs:** `docs/third-party-assets.md:40` no longer names `docs/images/` (the two deleted PNGs
  were its only tracked files); `docs/mockups/` remains.
- **Followups left:** the three sample fixtures still carry `"paperName": "The Daily Tea"`
  (`compact-brief-edition.json:3`, `looks-edition-no1.json:3`, `page-contract-edition-no1.json:3`) — data-only,
  and no test pins their paper name; the untracked archive mention stays for the manager.
- **Checks at the pass-2 tip (BASE `0aab0be8e`):** `make verify-changed` green (21 test files, vitest 232
  passed, Playwright 35 passed, static 12.6 s + tests 16.3 s = 32.9 s); `npm run check` 0 errors / 3 warnings;
  `make check-sizes-changed` exit 0 (vacuous: no `.py`/`.svelte` change); `make verify-static-delta` PASS (new
  0; 0 introduced, 0 pre-existing, 0 fixed); `rederive.py` at the clean tip; `make tip-audit ARGS=--require-tip`
  65/66 · 1 red (`suite`: `evidence/suite_green.json` read at the floor sha — the lander's `make land-suite`),
  0 of 4 walls STALE (wall inputs unmoved, so no `walls-refresh`).
