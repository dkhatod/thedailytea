# curated-stale-tests-d59-1 — work log

**Wall clock:** 2026-12-19T03:57:18-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 9169fadd7   **Tip at end:** 9169fadd7   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-19T03:57:18-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-stale-tests-d59-1 /tmp/wt-stale1 lane/curated-oracles-repin-1", "exit": 0, "why": "worktree at d04faa03d with corpus present"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly -n 2 --timeout=0 <6 owning nodes>", "exit": 1, "why": "pre-state: 6 failed in 279.36 s; log /tmp/stale1-pre.log"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/probe_live2.py, /tmp/probe_p2b.py, /tmp/probe_band2.py, /tmp/probe_more.py", "exit": 0, "why": "members have 0 ALSO prims and more.curated_out; More overlaps are 10 article.cut continuations; body foreign groups are preview:band/band/band-rows/tape"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q ... (post run 1)", "exit": 1, "why": "5 passed, 2 failed: fixture missing token labels (route.unknown_kicker_code); band group band:/-rows not accepted"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed d04faa03d --base d04faa03d", "exit": 1, "why": "first draft 5 files over budget (budgets exact at base) -> splits: curated_real_nights.py, curated_story_labels.py, test_curated_route_desk_form.py, test_curated_story_dupes.py"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly -n 2 --timeout=0 <final 6 nodes + new pin + moved dupes>", "exit": 0, "why": "8 passed, 1 skipped (AniList label file absent) in 323.23 s"}
{"t": null, "stamp": "none", "cmd": "mutation proof: forms.json news desk_id news->world; curated_story_labels.py drop room-wire-quiet", "exit": 1, "why": "drawing failed art.forms (route.fallback); labels failed 107 grouped pairs outside named captures"}
{"t": null, "stamp": "none", "cmd": "mutation proof: form_compose.py style.labels lookup -> None", "exit": 1, "why": "reading-front node failed at line 224 (kicker printed token fallback)"}
{"t": null, "stamp": "none", "cmd": "mutation proof: returned.py also.returned -> also.held", "exit": 1, "why": "phase2 node failed 'states no also.returned reason'"}
{"t": null, "stamp": "none", "cmd": "mutation proof: more_entries.py drop also members from _pool", "exit": 1, "why": "phase2 node failed 'member is neither in More nor refused by More'"}
{"t": null, "stamp": "none", "cmd": "mutation proof: band.py principal band: -> bandz:", "exit": 1, "why": "pairing reading-page node failed 84 foreign primitives outside accepted band"}
{"t": null, "stamp": "none", "cmd": "mutation proof: more_entries.py ignore printed ids and rank pool first", "exit": 1, "why": "pairing More node failed 67 repeated items"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py && uv run python scripts/context_map.py --write", "exit": 0, "why": "lowered size budgets (pairing 110, stories 253, phase2 388), refreshed concepts and context map"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check/format, pyrefly check <9 changed files>", "exit": 0, "why": "all green; fixed ledger Optional and unused imports"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed d04faa03d", "exit": 0, "why": "0 unmarked comments added"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base d04faa03d", "exit": 0, "why": "no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed d04faa03d --base d04faa03d", "exit": 0, "why": "10 changed files, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=d04faa03d45c992310b28b77f583c0df8002ffde", "exit": 0, "why": "green for 10 files: ruff/format/pyrefly 0 errors, vulture ratchet skipped, sizes 0 over, comments 0 unmarked, doc sweeps and context-map green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base d04faa03d45c992310b28b77f583c0df8002ffde", "exit": 0, "why": "PASS: 0 introduced, 0 pre-existing (ruff/format/pyrefly/sizes)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=d04faa03d45c992310b28b77f583c0df8002ffde", "exit": 124, "why": "static stage green; tests 31/35 by 570 s, then memguard receipt 602 s / peak 2005 MB / exit 124 killed the worker on pre-existing test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan (composes every corpus day x 2 frames); node down F"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "enforced logs 0 red after adding section 10"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "96/97 checks pass; only RED is the lander's stale suite_green receipt at f3dab3b70fdc (same on the base lane)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --check", "exit": 0, "why": "green — context-map.json matches this tree"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "every pin matches this tree; 0 of 4 walls stale after scenarios re-read"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly -n 2 --timeout=0 --deselect ...test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan <8 verify-changed files>", "exit": 0, "why": "owning groups: 33 passed, 1 skipped in 263.93 s (skip = AniList label file absent)"}
```

## 1. Where I started, and why there

At the six red nodeids the brief named on `d04faa03d`, all reproduced on the corpus before any edit (6 failed in 279.36 s, log `/tmp/stale1-pre.log`). I read HEAD, the audit clusters 6/8/9/11/14, GAP-01/GAP-09, ADR-0088 am.19 and the defining commits (`969edc8e7`, `9820078f7`, `35b225226`).

## 2. The recon that paid, and the recon that did not

Paid: probing the composed plan before rewriting. On `live-2026-11-16-desks` members print 0 primitives and are named by `more.curated_out`; the pairings' More overlap is exactly the ten `article.cut` continuations (D128/D130) and zero band ids; the accepted band's group ids are `preview:band:<story>`, `band:<story>`, `preview:band-rows:<story>` and the desk-owned `band:desk:<desk>`/`preview:band-rows:desk:<desk>`; the host `src-astralcodexten` sits on the substack desk with no route, which is why `art.forms` was empty. Did not pay: assuming the drawing fixture just needed `watching` renamed to `anime` (the anime route needs shape `programme` which the day does not hold); and assuming More repeats only band teasers (the live overlaps are cut continuations).

## 3. Decisions, and what decided them

- Rewrote the six nodes to the current contracts: D59 zero ALSO primitives with every member accounted in More (printed once on More or a More refusal, ledger keys present); kicker expects style label `News` while the fixture keeps the token fallback so the style-label precedence bites; reading pages accept only the From More band (owner in the page's feats or a real desk) and the picture tape; More accepts only a cut continuation under its own `more:desk:<desk>`; room-wire's 429 unlabelled pairs are constrained to the named four-capture set with zero stray pairs; drawing hosts map their own source to the routed news desk and a new pin test holds a real desk's form.
- Recorded the accepted From More band ruling as a dated `docs/decisions.md` note quoting GAP-01/GAP-09 and D172-D174/D221, and flagged one-print ownership as GAP-01 open rather than flipping the test.
- Budgets were exact at base: split helpers/adjacent tests into `curated_real_nights.py`, `curated_story_labels.py`, `test_curated_route_desk_form.py` and `test_curated_story_dupes.py`; rederive lowered the remaining rows. No product change.

## 4. Dead ends, with their price

- First kicker edit removed the fixture's `kicker.reading.labels`; the route validator requires the code in the token labels (`route.unknown_kicker_code`), costing one test run (~2 min).
- First pairing rewrite accepted only `preview:band:`; day-2026-11-30 phone and day-2026-12-01 a4 also print `band:<story>`, `band:desk:<desk>` and `preview:band-rows:desk:<desk>` (~5 min to rediscover with a probe).
- Owner check assumed the band's desk equals the page's own item desk; day-2026-12-01 a4 p28 (substack feature in the briefing section, band owner `desk:news`) disproved it, so the desk owner check is membership in the edition's real desks (~3 min).
- Two More mutation proofs did nothing: dropping printed from `_held` while ledger leftovers still ranked first, and passing only `front` to `collect_more` (features still ranked behind leftovers). The bite needed both printed ignored and pool ranked first (2 runs, ~5 min).

## 5. What I could not find

The AniList duplicate label file (`harness-local/agent-workflow/evidence/r11-labels/anilist_dupes.jsonl`) is absent in this worktree, so the moved test skips; the four room-wire captures have no gold labels, only the named-scope constraint. No owner ruling for a one-print band+More contract beyond GAP-01's open status.

## 6. Where I waited

On the corpus-test runs (pre 279.36 s; post2 268.69 s; final 323.23 s), on the two More mutation runs (151 s, 150 s), and on `verify-changed` hitting its 600 s guard (31/35 tests done, peak 2005 MB, exit 124) on the pre-existing all-corpus node.

## 7. What I would delete, and what I would keep

Keep: the probe evidence that More repeats are `article.cut` continuations, and the two helper splits. Delete later: the stale token label `Reading / News · featured` in `tokens.json` once nothing needs its fallback, and GAP-01 when one-print ownership lands.

## 8. What I would tell the next lane, in three lines

Read the composed plan before believing a stale assertion: D59 members are `more.curated_out`, not lost. Budgets are exact at base; split helpers/adjacent tests rather than compressing code. Mutate the product and watch the rewritten node red before calling a rewrite proof.

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — the brief named the files and the audit named the clusters.
- `make explain`: `not_run` — each red was read from its owning test output and the probes.
- `make cost`: `not_needed` — no wide gate started; owning runs and probes ran bounded.
- `make verdict`: `not_run` — the lane reports its nodes; the merge question is the owner's.
- `make lanes`: `not_run` — all edits live in this lane's own worktree /tmp/wt-stale1.
