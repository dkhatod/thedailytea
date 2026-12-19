# curated-oracles-repin-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T01:13:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add --detach /tmp/wt-pred8a 1b1fd36b5", "exit": 0, "why": "pre-d8a comparison worktree; corpus included"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cor1/diff_plans.py (pre-d8a vs HEAD cheap days)", "exit": 0, "why": "pre-d8a hashes equal baseline 6/6; HEAD differs at one leaf per plan: findings[i].params.tried"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --write && --check", "exit": 0, "why": "re-pinned 6 findings-only hashes; 6 of 6 match in 2.1 s"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cor1/rebuild_compositions.py /tmp/wt-cor1 /tmp/cor1/compositions_new.json --write", "exit": 0, "why": "re-baselined both refetched nights: 26.1 s + 27.0 s compose; keys 20->35 and 22->37; 19/20 existing pages moved"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cor1/variety_probe.py /tmp/wt-cor1 /tmp/cor1/variety_head.json", "exit": 0, "why": "corpus compose 244.0 s; 22 editions (8 fixtures, 14 real incl 4 room-wire captures), no refusals"}
{"t": null, "stamp": "none", "cmd": "uv run python /tmp/cor1/variety_probe.py /tmp/wt-pred8a /tmp/cor1/variety_pred8a.json", "exit": 0, "why": "pre-d8a probe 537.3 s; every fixture/real/sameness/mean/consecutive/named-pair value EQUAL to HEAD"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_variety.py -q --tb=short (before re-pin)", "exit": 1, "why": "6 failed, 5 passed in 222.36 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_page_compositions.py -q --tb=short (before re-baseline)", "exit": 1, "why": "2 failed (19 pages 12-01, 20 pages 11-30), 4 passed in 105.35 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_variety.py -q (default 300 s guard)", "exit": 1, "why": "5 passed, 6 errors in 301.70 s: module fixture hit TimeoutError after 300s on a loaded host"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest backend/tests/test_curated_variety.py backend/tests/test_curated_page_compositions.py backend/tests/test_page_hashes.py backend/tests/test_curated_template_wins.py backend/tests/test_curated_walk_templates.py -q", "exit": 0, "why": "final tree: variety 11 passed in 233.37 s; combined other 17 passed in 109.78 s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0", "exit": 0, "why": "green for 3 file(s) in 20.2 s: ruff/format/pyrefly, sizes, comments, doc sweeps, context map"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0", "exit": 0, "why": "PASS: 0 introduced, 0 pre-existing (ruff/format/pyrefly/sizes)"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0", "exit": 0, "why": "seam=0, no seam touches detected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0 --base 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0", "exit": 0, "why": "0 over budget, 0 over ceiling; rederive lowered rows to 296 and 635 (both 100 % of lowered budget)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0", "exit": 0, "why": "0 unmarked comments added after why markers"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py; uv run python scripts/context_map.py --write; --check", "exit": 0, "why": "pins clean at afc6b632a; walls read at 92faa081e (parameter-proofs 80.7 s, scenarios 10.3 s); context-map green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "96/97: suite green stale at f3dab3b70fdc (needs make land-suite on a clean tree); 0/4 walls stale; same red as base lane"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "own log lint green"}
```

**Wall clock:** 2026-12-19 01:13 -> 02:05 (-05:00) (52 min)   **Commands:** 39 logged   **Guarded seconds:** ~2 100 s of compose/probe
**Tip at start:** 29943ebb6d4a3a0bf91088785b0f0ea9ba6443e0   **Tip at end:** final sha in report (afc6b632a + context map)   **Files touched:** 11 tracked

## 1. Where I started, and why there
Worktree /tmp/wt-cor1 (`git coworktree add`) from `lane/curated-template-wins-fix-1` @
`29943ebb6`; comparison worktree /tmp/wt-pred8a at `1b1fd36b5` (`d8aec9326^`); corpus and
`.env` present; OptMem skipped. Brief premise corrected at the top: `4da91b33b` does **not** add
declined offers to `tried`; it removes the declined offer name from `tried` because
`search.arrangements` now composes only the default map (ADR-0088 amendment 39,
`arrangement_offer.py::declined_offers` keeps them in the allowance denominator). Pages unchanged.

## 2. The recon that paid, and the recon that did not
- Cheap-day leaf diff pre-d8a vs HEAD: pre-d8a sha equals baseline 6/6; HEAD has **one** diff leaf per
  plan: `findings[3].params.tried` (quiet), `findings[14]/[17]` (watching), `findings[23]`
  (nopictures) — old tried had 5 parts, new 4 (the declined `news:brief_columns+...` offer went).
- Compositions: baseline 20 old keys (12-01) / 22 (11-30); current paper has 35/37 non-composed pages;
  19 and 20 existing pages moved (matches audit cluster 2); new baseline writes all 35/37 pages.
- Variety probe HEAD vs pre-d8a: all fixture/real/sameness/mean/consecutive/named-pair values equal;
  pins predate Anime/cover changes and the four `room-wire-2026-12-02` captures.
- Did not pay: pruning every `tried` key and hashing failed because baseline keeps the unchanged int
  `tried=2` leaf; direct leaf diff was the proof.

## 3. Decisions, and what decided them
- Re-pin page hashes findings-only only after proving pre-d8a equality leaf by leaf; page assertions
  untouched (7 pass, baseline covers 3 days x every frame).
- Re-baseline page compositions for both refetched nights from the current accepted paper, keeping
  the two nights as the oracle; docstring names the accepted changes (`4e054d17c` cover type-front,
  `69b90f663`/`4782502ee` editor leads, tables/facts) and the 19/20 moved pages.
- Variety: audit cluster 7 is 4 A pin nodes + 2 C room-wire membership/pair nodes; brief item 3 and
  audit recommended lane 2 explicitly assign all six pins here, so all six are re-pinned (including
  `room-wire-2026-12-02`), with the A/C split recorded in the report.
- Line budgets were exactly 297/643 at base, so verbose dated notes would exceed them; each pin got a
  one-line `why:` marker (comment gate) with the full reason in this worklog.

## 4. Dead ends, with their price
- /tmp script shadowed stdlib `struct` (sys.path[0]) -> scripts moved to /tmp/cor1 (~1 min).
- `check_comments` and `check_sizes` reddened on the first draft (18 unmarked comments, 2 files over
  budget by 12/27 lines); rewrote additions as why-marked one-liners and trimmed stale pinned-comment
  prose (~5 min, zero code lines changed).
- Default 300 s per-test guard killed the variety module fixture at 301.70 s on a loaded host; reran
  with `TDTOBS_TEST_TIMEOUT_SECONDS=0` (audit records the same guard on loaded hosts).

## 5. What I could not find
No writer script exists for `page_compositions_baseline.json`; rebuilt with the test's own
`_keyed_pages` logic in a /tmp script and validated byte format against the tracked file. The A/B/C
counts come from the 19 Dec audit because the audit's B/C red clusters were out of scope here.

## 6. Where I waited
Variety compositions: 222 s (before), 233–301 s (after) each; compositions nights: 2 x ~26 s compose
(105–169 s test); pre-d8a variety probe: 537.3 s; HEAD probe: 244.0 s.

## 7. What I would delete, and what I would keep
Delete the old verbose comment history from `test_curated_variety.py` (moved to git history; frees
budget). Keep `page_hashes.py`'s field/page digest split: it is what let the findings-only proof be
one command.

## 8. What I would tell the next lane, in three lines
Run `TDTOBS_TEST_TIMEOUT_SECONDS=0` for `test_curated_variety.py`; the module fixture is ~250–300 s
and the default 300 s guard can fire. The compositions baseline has no writer script — replicate
`_keyed_pages` excluding `anime`, `youtube`, `colophon`, and include every current page.
Never re-pin page hashes before composing pre-d8a `1b1fd36b5` and diffing leaves.

## 9. Honest numbers
- 6 page hashes re-pinned findings-only (evidenced: `page_hashes.py --check` 6/6, 2.1 s).
- 2 refetched nights re-baselined 20/22 -> 35/37 pages (evidenced: rebuild log).
- 6 variety pins re-pinned (evidenced: probe HEAD 244.0 s, pre-d8a 537.3 s, all equal).
- Owning tests green: variety 11 in 233.37 s; compositions+hashes+templates 17 in 109.78 s (evidenced:
  final logs). Estimate of lane time ~52 min (unevidenced rough wall clock).

## 10. Tools I did not use, and why (an enum, not a feeling)

- `make find`: `not_used` — the brief named the files and the audit named the clusters.
- `make explain`: `not_run` — the reds were read from the owning test output and the audit table.
- `make cost`: `not_needed` — no wide gate started; probes ran bounded in /tmp/cor1.
- `make verdict`: `not_run` — the remaining B/C reds are enumerated from the 19 Dec audit.
- `make lanes`: `not_run` — all edits are in this lane's own worktree /tmp/wt-cor1; no shared claim.
