# STATE — lane/land-precheck-merged-1 (rot #4: fast merged-tree precheck)

**Next command:** `cd /tmp/wt-lpm1 && uv run python scripts/land_precheck.py --base 9c079cb3b`
(the land-74 floor: the 100-file land-75 merged diff is the representative landing to time).

**What exists now (working):**
- `scripts/land_precheck.py` — six ordered bounded stages, stop at first red, one line each
  (static · doc-freshness · static-delta · sizes · owning-tests · derived-pins).
- `scripts/land_check.py` — `--precheck` mode (`make land-check BASE=<sha> ARGS=--precheck`) and
  `pins(root, run, pins_only=True)`; its 900 s cap and its six steps are untouched.
- `harness/scripts.toml` — `land_precheck` row + dated `[[raise]]`; `scripts_inventory.json` written.

**Open:** the red-first tests (`scripts/tests/test_land_precheck.py`, scratch worktree with
E501 / expired freshness / stale derived pin / failing owning test), the LANDING.md section, the
worklog, `size_pins --write`.

**Last thing that worked:** `uv run python -m pyrefly check scripts/land_check.py scripts/land_precheck.py`
→ 0 errors; `rederive.py --pins-only` idea dropped because rederive.py is at its 214-line budget.
