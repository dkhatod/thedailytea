# STATE — lane/view-failures

**Next command:** `perl -e 'alarm shift; exec @ARGV' 120 .venv/bin/python evidence/projection/census.py`
(re-derive `evidence/projection/census.json` for the new view.py line count), then `make walls-refresh` and
`make tip-audit ARGS=--require-tip`.

**Open question:** none blocking — `view failures --full` is byte-identical to `scripts/escapes.py`
(7056 B, cmp clean, exit 0); corrupt-ledger temp-root parity passes in all four modes.

**Last thing that worked:** 48 passed / 1 skipped (the walls baseline is dirty) on
`pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q`;
the one failure is census.json stale (view.py grew past its recorded lines).
