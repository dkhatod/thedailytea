# critic-axes-1 — the scout's Adopt-now for editorial quality

**Lane:** `lane/critic-axes-1` off `origin/land/final5` at `0ddc4e9c131229085e455814ddfd0f1ec1c9e745`.
**What it ships:** the badness-floor guard (never in the rank), `critic.measure_off`, the
eight-axis 0-5 rubric, `critic.axis_score` and `critic.variety_distance` as stated readings,
and `dev/pairwise.py` with fixture tests. No weight change, no walk change.

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin && git coworktree add -b lane/critic-axes-1 /tmp/wt-cqa1 origin/land/final5", "exit": 0, "why": "lane base"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_critic_axes.py backend/tests/test_curated_pairwise.py -q", "exit": 1, "why": "red first: missing readings and pairwise modules"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_critic_axes.py backend/tests/test_curated_pairwise.py -q", "exit": 0, "why": "19 passed"}
{"t": null, "stamp": "none", "cmd": "uv run lint-imports", "exit": 0, "why": "13 contracts kept"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=0ddc4e9c131229085e455814ddfd0f1ec1c9e745", "exit": 1, "why": "first pass: 11 files over budget; fixed by module splits"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=0ddc4e9c131229085e455814ddfd0f1ec1c9e745", "exit": 0, "why": "22 changed files green"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=0ddc4e9c131229085e455814ddfd0f1ec1c9e745", "exit": 0, "why": "scoped gate (detached to /tmp/vc-cqa1.log)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "concepts refreshed"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "3 red: lander suite receipt, parameter-proofs/scenarios stale"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "pre-existing 41 reds; our lane log checked"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c131229085e455814ddfd0f1ec1c9e745", "exit": 0, "why": "no seam touches"}
```

## 1. Where I started, and why there

The brief pointed at `records/studies/editorial-quality-scout-2026-12-17.md` §3, §6 and §7,
`docs/harness/HEAD.md`, `critic/rules/`, `critic/variety.py`, `flow/compose_settle.py` and
`docs/art-direction.md`. I read the scout's audit, the eight-axis anchors, the calibration
design and the Adopt-now list before touching code.

## 2. The recon that paid, and the recon that did not

- **Paid:** `flow/` must not import `critic` (import-linter contract; `uv run lint-imports`
  13 kept). The guard takes the measurement from `critic/checks.py::Judge.badness` through
  `book.compose`; `flow/settle_guard.py` owns the veto and `settle_winner` calls it.
- **Paid:** composing two fixture days showed real body measures are 29-46 characters per line
  in the 306 px column (74 at 646 px / 12 px), so the magazine range is 28-72 in
  `tokens.json` (`space.measure_floor_chars`, `measure_ceil_chars`).
- **Paid:** `make check-sizes-changed` named 11 files over budget after the first edit. Fixed
  by splits (`contracts/token_values.py`, `contracts/tokens_space.py`,
  `contracts/tokens_error.py`, `critic/check_facts.py`, `critic/report_text.py`,
  `critic/rules/cover_lead.py`, `critic/rules/measure.py`, `flow/cuts.py`,
  `flow/settle_guard.py`, `flow/settle_caps.py`): 22 changed files, 0 over budget.
- **Did not pay:** searching `docs/adr` for ADR-0196 found nothing; it lives on unlanded
  `lane/repo-context-layers-pass3` (per `briefs/review-repo-scaffolding-1.md`). The rubric
  follows its rule (pointers, no rot-prone counts, no false claims) without authoring it.

## 3. Decisions, and what decided them

- **Stated means never charged.** `critic.measure_off`, `critic.variety_distance` and
  `critic.axis_score` live in `Report.stated`, never in `Report.findings`/`badness`, and
  nothing new enters `flow/search.rank`. `PROVISIONAL_WEIGHTS` unchanged.
- **The floor is style data and unset.** `style.fit.badness_floor` is `None` in the magazine
  until `critic-calibration-1` states it; the guard is inert while unset.
- **`as_dict` adds `stated` only when non-empty**, so stored reports keep their shape.

## 4. Dead ends, with their price

- The first guard test used a synthetic ledger with no printed bodies; `settle_winner` saw
  empty fingerprints and reported `layout.settle_cycle` beside the guard reason. The test
  filters that synthetic cycle and keeps the guard assertions exact.
- Running `test_curated_variety.py`/`test_curated_compose_settle.py` directly exceeded the
  300 s tool wait; `make verify-changed` is the right runner (detached, logged).

## 5. What I could not find

No existing consumer of `critic/variety.py` distance; `critic/readings.py::variety_reason`
is the first reader, surfaced through `Report.stated`. ADR-0196 is not on this base.

## 6. Where I waited

On `make verify-changed`: the changed `contracts/` and `flow/` files put most of the backend
suite in its import closure, so it ran detached to `/tmp/vc-cqa1.log`.

## 7. What I would delete, and what I would keep

I would delete nothing user-visible. The one move I believe in:
`critic/rules/text.py::leadrepeat` moved to `critic/rules/cover_lead.py` (imported back as
`text.leadrepeat`) so the text rules carry the measure reader inside budget without
compression; same behaviour, same RULES entry, same tests.

## 8. What I would tell the next lane, in three lines

- `critic-calibration-1`: `dev/pairwise.py` takes `--items` and `--verdicts` JSON (optional
  `--scores`); `blind_pairs`, `contests_from_verdicts`, `bradley_terry`, `cohen_kappa`,
  `krippendorff_alpha`, `spearman`, `agreement`, `predictiveness` are importable.
- The floor number goes in `styles/magazine/paper.json` `fit.badness_floor`; the guard reads
  `Judge.badness`, which exists only on `critic.checks.Judge` (dev tools pass a plain
  `rhythm.score` and stay unguarded).
- Every stated reading is in `Report.stated`; `as_dict` adds the `stated` key only when non-empty.

## 9. Honest numbers

- New tests: 19 (`test_curated_critic_axes.py` 9 + `test_curated_pairwise.py` 10), green in
  0.25 s before the splits; `verify-changed` result is in the final report/log.
- `dev/pairwise.py` Bradley-Terry on 20 items / 380 presentations: unevidenced (fixture only,
  <0.3 s). Guard cost per settling pass when a floor is set: one `critic.critique` call
  (~52 ms per the scout); unevidenced on a real day.

## 10. Tools I did not use, and why (enum)

- `make find` — `not_used`: `grep -n` over the files the brief named was cheaper.
- `make explain` — `not_used`: the red gates (`check_sizes`, `static_changed`) printed their own fix lines.
- `make cost` — `not_used`: the heavy run was `verify-changed`, already bounded in its own log.
- `make verdict` — `not_used`: the brief's checks named `verify-changed`, sizes, static, seam, rederive, tip-audit, log-lint.
- `make lanes` — `not_used`: this lane edited only files its brief scoped.
