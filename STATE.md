# STATE — lane/denominator-build

**Next command:** `make selftest ARGS=--only denominator` on a clean tree, then `uv run python scripts/check_sizes.py --changed --base 4451c1f8a`.
`docs` for the new command and a `harness/selftest.toml` row, then `check_sizes --changed`.

**Open question:** none for this lane. `docs/harness/LAW-QUEUE.md` is not on this tree (UNMERGED at
lane/law-track), so the law row is `? / ?` here by design; the ADR proposes §82 and this lane does
not touch the law.

**Last thing that worked:** `uv run python harness/bin/claims.py` prints
`claims: resolved 3/8 (37.5 %) — PARTIAL` from `harness/core/denominator.py` (the floor is opt-in
since the review), and `make denominator` prints six rows, `0 DENOMINATED · 3 PARTIAL · 3 UNKNOWN
· 0 UNREGISTERED · 0 CRASHED`, each store-backed row with its store's age, then the shared lake's
path and the bare-rate ratchet (`4 of 34 rate line(s)`, baseline a set of 4 `file:line` places).
