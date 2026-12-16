# Lane surface-ratchet-pass2 — state

Closes the blind review blocker on `lane/surface-ratchet`: `docs/projection-layer-design.md` §6 consumer
rows and sum now quote the census at this tip; the stale `tip-audit` PROVENANCE row says `[[registered]]`
+ `verify.yml:111-112` (invoker `ci:verify.yml`); the worklog's CI claim is corrected (verify.yml's
verify-fast runs no `scripts/tests`; nightly's `scripts-tests` does). `SURFACE_PINS` stayed 109/31/1 and
matches its owners.
Base: `8c7d233b6` (`lane/surface-ratchet`). Next command: re-derive at the final clean commit
(`uv run python scripts/rederive.py`), then `uv run pytest scripts/tests/test_projection_census.py
scripts/tests/test_explain_targets.py -q` and `make tip-audit ARGS=--require-tip`.
