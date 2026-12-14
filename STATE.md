# STATE — lane/green-base

**Next command:** `make reds ARGS="--from <junit.xml>"` from a **clean** tree, or plain `make reds` (~280 s for both
suites). The tool's own exit is on the last line; `make` collapses a failing recipe to 2, the same rule `make verdict`
documents.

**Last thing that worked:** all eight named reds fixed, each in its own commit (`356b7418d`, `168bf4bfd`, `d22dc9995`,
`fb34cb904`, `e3c25a897`, `accdfd7fd`, `9b1c303ec`). `make reds --from /tmp/fixed2.xml` → **exit 0**, `0 open · 4 accepted
(2 expire this week) · 8 fixed this month`. `make report ARGS=--check` → **0**. `make explain` → `0 unclassified`.
`check_sizes --changed 1084f1eaa` → 0 over budget, 0 over ceiling.

**Open question (the one that matters):** `harness/tests` does not collect at this base — `56e751e71` landed
`harness/tests/test_capacity.py` without `harness/core/capacity.py` (that module is at `3d4791e55`). Ledger row
`capacity-module-missing`, `accepted`, owner **capacity lane**, expiry **2026-12-16**. Land the module or the 18 rules
stay unmeasured; `make reds` only sees this because its run passes `--continue-on-collection-errors`.

**Also open, same owner:** `capacity-static-debt` (`accepted`, 2026-12-21) — 5 ruff findings + format drift in that file,
which is the whole of `static_delta`'s remaining 6 introduced.

**Known-good commands:** `uv run pytest scripts/tests harness/tests -q --continue-on-collection-errors --junitxml=/tmp/x.xml`
(280 s, shared CPU) → 2 failed / 1460 passed at 13:29, both failures fixed since (concepts ledger + a lanes flake).
`uv run pytest scripts/tests/test_verify_shard.py -q` → 5 passed, five consecutive runs 7.90–9.42 s.
