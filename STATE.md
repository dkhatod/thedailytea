# STATE — lane/vulture-ratchet-in-land

**Base:** `origin/land/final5` @ `8c4d8e04f` · **Worktree:** `/tmp/wt-vrl` · **Branch:**
`lane/vulture-ratchet-in-land`.

**What exists:** `scripts/vulture_ratchet.py` (one owner of the vulture @60 baseline ratchet:
exit 0 green / 1 new findings + triage hint / 2 NOT MEASURED; rc 3 = findings; removals notice),
`scripts/tests/test_vulture_ratchet.py` (8 tests), nightly `vulture-triage` step now one line
calling the script (heredoc deleted), land path: `verify-static` whole-tree + scoped when FILES
touch `backend/app`, `verify-static-changed` via `VULTURE_RATCHET_SCOPED` when the diff touches
`backend/app`; `explain_gates.py` + 3 docs + `reachable_pins.json` live 296.

**Next command:** run `uv run python scripts/rederive.py` at the final clean commit (refreshes
census/EXPECTED/report/STALE walls: Makefile + explain_gates moved all four walls), commit the
derived pins, then `make tip-audit ARGS=--require-tip` at the final sha.

**Last thing that worked:** red-first probe — appended unused def to `backend/app/api/errors.py`
→ script exit 1 and `verify-static-changed` red on `NEW …`; restored → 482 current, 0 new, 0
removed, green. `static_delta --base 8c4d8e04f`: PASS 0/0/0. Owning tests 92 passed.
