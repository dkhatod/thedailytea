# Lane `land-train-derive-docs` — state

**Done on this branch.** The three doc writers are mechanical and in `rederive` + `land_train.DERIVED`:
- `docs/adr/README.md` — `scripts/adr_index.py --write` via `scripts/rederive_docs.py`
- `docs/concepts.md` — `scripts/concepts.py --write` via `scripts/rederive_docs.py`
- `docs/projection-layer-design.md` + `scripts/view.py` census `full_budget_bytes` — `scripts/projection_quotes.py --write`
  (with `scripts/projection_doc.py`)
`rederive.py` order: adr index + concepts (census counts those docs as consumers) → census → EXPECTED →
reachable → projection quotes → report → stamps. `land_train.DERIVED` includes `rederive.DOC_PINS`.
`rederive.py` 214/214 and `land_train.py` 685/685 (no ceiling raised).

**Tests:** `scripts/tests/test_projection_quotes.py` (7), `scripts/tests/test_land_train_derived_docs.py`
(9 synthetic + 1 real-train integration), `scripts/tests/test_rederive_docs.py` (8); `verify-changed` green
102 passed / 1 skipped / 98 s.

**Checks run:** rederive clean; check_sizes 0 over; static_delta PASS; seam gate 0 seams; verify-changed green;
tip-audit 69/70 (1 red = lander's suite receipt); log-lint this lane green (36 pre-existing reds); verify-docs
blocked only by pre-existing scrub findings (same 6 at base). No merge, no push.

**Next:** land `lane/land-train-derive-docs`; QUEUE-PLAN.md (shared) updated: 14 of 45 trainable (was 4),
31 keep a source conflict (live queue 18 of 50).
