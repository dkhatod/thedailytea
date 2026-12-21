# Work log — curated-template-wins-fix-1

## LOG

```jsonl
{"t": "2026-12-19T00:05:33-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/curated-template-wins-fix-1 /tmp/wt-ctwf1 origin/land/final5", "exit": 0, "why": "lane worktree at 746ebe584; opening row derived from the wip commit time (no make lane-start in this lane)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --check (pre 1b1fd36b5, HEAD 746ebe584, fixed)", "exit": 1, "why": "pre 6/6 match baseline, HEAD 6/6 moved (quiet phone + watching a4 pages), fixed 6/6 findings-only"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_template_wins.py backend/tests/test_curated_walk_templates.py -q -p no:randomly --tb=line", "exit": 1, "why": "red-first at 746ebe584 before the fix: 3 failed, 1 passed in 4.38 s; green after: 4 passed in 1.07 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 746ebe584", "exit": 0, "why": "PASS: 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 746ebe584", "exit": 0, "why": "seam gate passed, executed 2 seam check(s) for curated"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "Contracts: 14 kept, 0 broken"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "96/97 checks pass, 1 red: evidence/suite_green.json stale (land-suite receipt, needs make land-suite on a clean tree; not run in this lane)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=746ebe584", "exit": 2, "why": "static green 16.7 s; selected 268 of 884 test files, 2 564 nodeids; tests hit the 600 s cap (603.6 s) -> exit 2 NOT MEASURED (total 627.5 s)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q -p no:randomly --tb=line", "exit": 0, "why": "36 passed in 5.68 s (seam-required checks from harness check)"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 0, "why": "§10 232/232 blocks, LOG 234/234 blocks, 0 red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py; uv run python scripts/context_map.py --check", "exit": 0, "why": "rederive clean fixed point; context-map green"}
```

**Lane:** `curated-template-wins-fix-1` · **Started:** `746ebe584` (`origin/land/final5`, land-78) ·
**Worktree:** `/tmp/wt-ctwf1` (branch `lane/curated-template-wins-fix-1`), corpus present.
**Comparison worktrees:** `/tmp/wt-ctwf1-pre` (detached `1b1fd36b5` = `d8aec9326^`),
`/tmp/wt-ctwf1-head` (detached `746ebe584` for cost timing). All created with
`git coworktree add`; no OptMem.

## What I found (reproduction, before any code)

* `uv run python scripts/page_hashes.py --check` on the cheap days (6 plans):
  * pre-`d8aec9326` (`1b1fd36b5`): **6 of 6 plans match** baseline `883b201f2`; 6.9 s cold,
    3.4/3.5/3.7 s warm (3 runs).
  * `746ebe584` (skip): **6 of 6 moved**; 4.0 s cold, 0.9/1.0/1.1 s warm. Paths moved on
    `quiet-2026-11-10` phone (`pages[1] (news)`, `ledger`, `reading_order`, `score`,
    `findings`) and `watching-2026-11-15` a4 (`pages[1] (contents)`, `pages (7 -> 8)`,
    `reading_order`, `score`, `findings`); the other four cheap plans moved only at `findings`.
* Plan probes (`quiet-2026-11-10`, `watching-2026-11-15`, both frames; `compose_plans`,
  `CQA_FRAMES=phone,a4`): 2 days / 4 plans took pre **3.16 s**, HEAD **1.09 s**, fixed **1.69 s**
  (single runs, warm venv).
  * `quiet-2026-11-10` phone: pre `page.template` `briefing_lead` score 0.159, rhythm `entry`
    **1.0**, primitives per page `[11, 21, 30, 43]`, `reading_order` 105. HEAD `still_hero` 0.384,
    `entry` **0.0**, `[11, 19, 30, 43]`, order 103.
  * `watching-2026-11-15` a4: pre `display_page` 0.179, `entry` **0.5**, 7 pages,
    `[24, 15, 14, 40, 17, 74, 14]`, order 198. HEAD `still_hero` 0.474, `entry` **0.0**, 8 pages,
    `[24, 15, 14, 35, 8, 17, 74, 14]`, order 201.
  * The audit's ledger print share 0.1597 -> 0.0378 and 2 primitives / 2 reading-order entries
    lost are confirmed by the same numbers (ledger re-read from the audit row, not recomputed here).
* `test_curated_walk_templates.py::test_the_walk_spends_no_template_candidate_and_keeps_its_budget`
  is green at HEAD (firewall: `template_calls == 0`, composes before axes = arrangements × steps).

## The fix (root, not a revert)

1. **Gate the family by material fit** — new `backend/app/curated/flow/template_offers.py` owns
   `filler_for` / `opens` (the composer's own probe filler and 0–90 % body fit rule, shared with
   `deskflow._composer`), `templates_for` (moved from `search.py` so search stays at its line
   budget) and `template_offers(style, plan, facts, cuts, frame)`. Per desk with items in
   `TEMPLATE_ORDER`, it probes the material and returns the fitting templates **other than the
   desk's first-fit template** — the only names that can change the printed page. A desk whose
   material opens on one template offers nothing.
2. **`search.templates` takes `offers`** (default `None` keeps the format's whole order for direct
   callers `test_curated_crown.py` / `test_curated_budget.py`); `arrange.walked` calls it only
   when `template_offers` is non-empty and passes the map.
3. **Budget stays an input** — `arrange.walked` still adds the template offer's would-be composes
   (all `templates_for` names × steps) to the allowance denominator, and template composes now
   record identity/cost through `offered_compose` without charging the counter a second time
   (`flow/walk_compose.py::WalkComposes`; moving the walk's compose callbacks out also kept
   `arrange.py` inside its 309-line budget). `layout.candidate_budget` bound on
   `watching-2026-11-15` a4 is 2 at pre-`d8aec9326`, `746ebe584` and with the gate.
4. **Docs truth** — ADR-0088 amendment 38 rewritten (title/status/Context/Decision/Consequences)
   with the corpus falsifier, the gate, measured cost and pins handoff; `docs/decisions.md`
   Provisional entry replaced by the corrected entry naming days + judge deltas; §3 of
   `docs/composition-engine.md` gained the gate bullet (the land docs stamp had dropped am. 38's
   §3 bullet); ADR index regenerated (`scripts/adr_index.py --write`); `templates.py` and test
   comments updated.
5. **Splits to stay inside size budgets** (0 over): `template_offers.py` and
   `walk_compose.py` are new modules; no budget raised; `rederive.py` lowered the three stale
   rows to the shrunk sizes. Final `check_sizes --changed`: arrange 279/279, deskflow 663/663,
   search 344/344, templates 249/249, 0 over budget, 0 over ceiling.

## Red-first oracle

* Added `backend/tests/test_curated_template_wins.py`: two corpus tests (skip only when the day's
  JSON is absent; corpus-guard reason like `test_page_hashes`), composing `quiet-2026-11-10` phone
  and `watching-2026-11-15` a4 through `services.curated_compose.compose_plans` and asserting the
  template win (`briefing_lead` + `entry` 1.0; `display_page` + `entry` 0.5 + 7 pages).
* Added a wiring test in `test_curated_walk_templates.py` (monkeypatches `search.template_offers`
  to offer one name, asserts one `search.templates` call and one candidate per step). The
  existing no-candidate firewall test is untouched and still green.
* **Red at `746ebe584`** (`uv run pytest backend/tests/test_curated_template_wins.py
  backend/tests/test_curated_walk_templates.py -q -p no:randomly --tb=line`): **3 failed,
  1 passed in 4.38 s** — quiet phone `['still_hero']`, watching a4 `['still_hero']`,
  `search.template_offers` missing. Committed at `735a5f13d`.
* **Green after**: 4 passed in 1.07 s; owning batch (template wins, walk templates, walk reuse,
  budget, telemetry) **22 passed in 1.84–2.57 s**.

## Gate cost + offers (measured)

* `/tmp/ctwf1-tools/gate_probe.py` over all 14 corpus days × 2 frames (28 calls):
  **gate total 0.08 s** (0.5–4.8 ms per call); whole probe 63.11 s dominated by loading the
  ~14 day plans, not the gate.
* Offers on the cheap days (blind = `templates_for` names): quiet phone 1 vs 4
  (`news: briefing_lead`), quiet a4 1 vs 4 (`news: second_still`), watching phone 1 vs 4,
  watching a4 3 vs 4 (`second_still, display_page, briefing_lead`), nopictures phone 1 vs 4,
  nopictures a4 **0 vs 4**. Heavy-2026-11-14 phone 3 vs 12; live-2026-11-16 a4 9 vs 12 (approx
  from gate log; see `/tmp/ctwf1-gate.txt`). This is why the skip's saving survives where it
  mattered: a desk with no second fitting template spends nothing.

## Post-fix evidence

* `test_curated_template_wins.py` green; cheap-day hash check after fix (warm, 3 runs):
  **1.4 / 1.1 / 1.2 s** (cold 1.9 s), **6 of 6 plans changed at `findings` only** — no `pages`,
  `ledger`, `reading_order` or `score` path moved.
* Plan compare pre-`d8aec9326` vs fixed for quiet phone/a4, watching a4/phone and nopictures
  phone/a4: **diff keys = `['findings']` only; equal after dropping `params.tried`** (the
  `4da91b33b` diff established in `docs/decisions.md`), except that before the allowance fix
  watching a4's `layout.candidate_budget` was 3 vs 2; after `offered_compose` it is 2 and the
  plans match pre-`d8aec9326` without `tried`.
* `test_page_hashes.py` after fix: 1 failed / 6 passed — the one red is
  `test_the_three_cheap_days_still_hash_to_their_baseline` naming 6 `findings`-only changes
  (`params.tried`), **not** the template regression. Not re-pinned here.

## Dead ends / what I did not find

* Tried to keep `template_offers` in `deskflow.py` and the compose wrappers in `arrange.py`:
  `check_sizes --changed` showed 4 files over budget and `rederive.py` refused (size pins); the
  first split attempt left search at 353/347 and templates at 252/251; moving `templates_for`
  and `WalkComposes` out fixed both without raising a ceiling.
* Considered a one-step template evaluation (incumbent settled step): cheaper still but could
  miss a win at another scale step and keeps the blind candidate count; rejected in ADR
  Alternatives.
* Could not re-time the five warm 16-source issues: their scratch DBs (`dailytea_cpt_1216` etc.)
  are not in this worktree; the gate's skip on a no-second-template desk is proved by the
  `nopictures-2026-11-13` a4 offers-empty probe and by `_composer`'s fallback semantics. Mark
  that saving claim as **evidenced on corpus, unevidenced on the warm-issue DB**.
* `make verify-changed BASE=746ebe584` currently stops at `wall-signal` (stale stamp after my
  commits); run `rederive.py` and commit stamps, then re-run (see final section).

## Deletion I believe in

* The **blind template-name loop** in the walk: composing a name the material cannot open on (or
  the first-fit name itself) always prints the incumbent page. The gate deletes that affordance
  from the walk while keeping `search.templates` complete for direct callers.

## Three lines for the next lane

1. `curated-oracles-repin-1`: re-pin `backend/tests/page_hashes.json` (6 entries, `findings`
   only — `params.tried` from `4da91b33b`) after this fix, and re-baseline the two
   `page_compositions_baseline.json` refetched nights (already stale pre-existing, audit
   cluster 2).
2. Do **not** re-pin before checking the template-win oracle stays green: `quiet-2026-11-10`
   phone must stay `briefing_lead` / `entry` 1.0 and `watching-2026-11-15` a4 `display_page` /
   `entry` 0.5 / 7 pages.
3. `corpus-quality-gate-1`: the corpus guard is the same `harness-local/corpus` rule as
   `test_page_hashes`; keep it as the only skip.

## Final checks (this lane)

- `make verify-changed BASE=746ebe584`: **NOT MEASURED** — static stage green in 16.7 s (ruff,
  format, pyrefly, sizes, comments, docs, citations, context-map, contracts); tests selected
  **268 of 884 files / 2 564 nodeids** and hit the 600 s run cap (tests 603.6 s, total 627.5 s,
  exit 2). Heavy because the diff touches four core `flow/` modules; ran owning tests instead
  (22 passed in 1.84–2.57 s) plus the two seam-required files (36 passed in 5.68 s).
- `uv run python scripts/static_delta.py --base 746ebe584`: **PASS** (ruff/format/pyrefly/sizes
  0 introduced, 0 pre-existing, 0 fixed; 7.13 s).
- `uv run harness/bin/harness.py check --fail-on-seam --base 746ebe584`: seam gate passed,
  2 seam checks executed for `curated`.
- `uv run lint-imports`: **14 kept, 0 broken**.
- `uv run python scripts/check_comments.py --changed 746ebe584`: **0 unmarked comments added**
  (added comments carry `# why: … · ADR-0088`; explanation moved into docstrings/ADR).
- `uv run python scripts/check_sizes.py --changed`: **0 over budget, 0 over ceiling** (arrange
  279/279, deskflow 663/663, search 344/344, templates 249/249 after derived lowering; no raise).
- `uv run python scripts/tip_audit.py --require-tip`: **96/97 pass**, 1 red —
  `evidence/suite_green.json` stale (requires `make land-suite` at this tree, a wide gate this
  lane did not run; the 4 walls are current at the final commit).
- `uv run python scripts/rederive.py`: clean fixed point, every pin matches; `context-map` green.

## 10. Tools I did not use, and why

- `make find`: `not_used` — the brief named the modules and the audit's probe scripts were in `/tmp/cqa-tools`.
- `make explain`: `not_used` — the red gates were read directly from the test output and ADR-0088.
- `make cost`: `not_used` — probes were bounded with `/usr/bin/time` and one hash check is 1.1–3.7 s; `verify-changed` ran detached because its attributable suite is 2 505 tests.
- `make verdict`: `not_used` — the one red (`test_page_hashes`) is reproduced at `746ebe584` and narrowed to findings-only; verdict is a land-run question.
- `make lanes`: `not_used` — all edits are in this lane's own worktree; no shared claim was needed.

## Estimates (tag)

* `evidenced`: gate cost 0.08 s / 28 calls; cheap-day check pre 3.4–3.7 s, skip 0.9–1.1 s,
  gated 1.1–1.4 s; cheap-day post-fix plans matching pre apart from `params.tried`; 6 findings-only
  hash diffs; 3 red → 4 green tests; 22 owning tests green; 0 over size budgets.
* `unevidenced`: warm-issue five-DB time saving under the gate (construction + corpus offers
  argument only); heavy-day cost recovery beyond the single gate-probe offer counts; any template
  win on the 4 corpus desk plans the audit left uncomposed (our gate offers on those days are
  shown in `/tmp/ctwf1-gate.txt`, but full compose timing was not measured).
