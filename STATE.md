# lane/lifecycle — STATE

**Next command:** `make life` (the page) or `uv run pytest harness/tests -k life` (the rules).
**Open question:** none. The instrument is landed on this branch; the two numbers it prints tonight
are both `NOT MEASURED`, and that gap (the claim ledger prunes at TTL, the lake has 15 gate runs
over 2 days) is the finding the page reports rather than a defect to hide.
**Last thing that worked:** `make life` on 2026-12-14 15:19 local — 45 events, cut
`sha256 747e1225… · 16577 B`, two consecutive `--no-append` passes print the same cut.
`static_delta --base 1084f1eaa` PASS, `check_sizes --changed 1084f1eaa` 0 over budget,
`make explain` 64 targets / 0 unclassified, `pytest harness/tests -k life` 22 passed.
**Split at the budget:** `scripts/life.py` (634 lines, decisions + page) and
`scripts/life_sources.py` (342, the four sources and the file), because 817 lines was over 700.
