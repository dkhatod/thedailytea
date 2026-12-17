# Lane `land-train-derive-budgets` — state

**Done on this branch.** Stacked `lane/land-train-derive-docs` @ `9fbe1c1de` + `lane/land-train-tree-provision`
@ `c818f3222` onto `34d5c55b4`, derived conflicts resolved `--ours` and re-derived.

**The budget cluster is mechanical.** New `scripts/size_pins.py --check/--write`:
- classifies the merged table against the measured tree; dead rows and rows whose file shrank below 50 lines are
  dropped; stale rows go through the **filtered** `scripts/check_sizes.py --write <paths>` (never the whole-tree
  form — the 247 recorded sub-50 rows stay untouched); both `>= 50` name hashes in
  `scripts/tests/test_check_sizes_write_tree.py` are recomputed with `names_50`/`pin`, the functions the test uses.
- **Never raises on its own:** a merged actual above the recorded `--ours` budget refuses exit 2 naming the file and
  writes nothing (both files rolled back on any post-write failure). New paths on the conflicting side lose their row
  with `--ours`; they get the ceiling, as the 349 unrecorded >= 50 files do.
- `rederive_docs.PATHS` (== `rederive.DOC_PINS` == spread into `land_train.DERIVED`) adds
  `scripts/size_budgets.json` + `scripts/tests/test_check_sizes_write_tree.py`; `rederive_docs.STEPS` runs size pins
  first (before adr/concepts → census → projection quotes). `harness/harness.toml` and `census*.py` stay out.
- `land_train.py` stays 681/681, `rederive.py` 214/214, `check_sizes.py` 439/439; `size_pins.py` 253/253,
  `test_size_pins.py` 339/339.

**Tests:** `scripts/tests/test_size_pins.py` (11: shrink lowers row / sub-50 kept, raise refuses naming the file and
writes nothing, pins move with a new >= 50 file and return, dead/shrunk rows dropped, conflict on each budget path
resolves + the fixture's pin test green, non-budget conflicts stop); `test_land_train_derived_docs.py` real train now
covers the pin-file conflict (14 passed); `test_rederive_docs.py` steps/PATHS updated. Mutations: dropping
`*rederive.DOC_PINS` → 4 red; bypassing the raise refusal → raise test red; hashing recorded names for
PINNED_WRITTEN_50 → 6 red.

**Checks run:** `make verify-changed BASE=34d5c55b4` green (142 passed, 1 skipped, static 8.0 s + tests 100.2 s);
`check_sizes --changed 34d5c55b4` 0 over; `static_delta --base 34d5c55b4` PASS; seam check "no seam touches";
`rederive.py` at the FINAL commit exit 0 with no writes; `tip-audit --require-tip` red only on the lander's suite
receipt; `make log-lint` this log passes (36 pre-existing reds). No merge, no push, no land-suite/verify-fast/full.

**Measured effect (QUEUE-PLAN.md, main checkout):** at live floor `origin/land/final5` `0ddc4e9c1` (18 Dec), 99
review files → 66 clean → 65 unlanded reviewed-clean; **trainable 19 -> 24 (+5)**; 41 blocked (census.py 16,
harness.toml 13, HOWTO-tooling.md 13, census_classes.py 10, arrange.py 7, ...). The brief's 14–18 -> 30–34 was a
premise miss: of 21 blocked lanes with a budget conflict, 16 also conflict on another non-derived path.

**Next:** land this lane (it stacks the two landed lanes' commits on `34d5c55b4`; rebase onto the moved tip when the
lander picks it up; `f23be2b05` on the tip re-pinned the same two hashes by hand before this writer existed).
