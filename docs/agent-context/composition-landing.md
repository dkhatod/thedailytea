# Composition card: landing and derived pins

Question it answers: What proves a composition change may land, and who owns generated evidence?
Entry point: `Makefile::verdict` (the merge question read from the lake), `Makefile::verify-static-changed`, `scripts/derive_manifest.py`, `scripts/rederive.py` and `scripts/wave_materialize.py`.
Consumes / produces: branch diff, commit sha and recorded test evidence -> verdict exit status, static checks, regenerated pins/concepts/codegen and a source-equivalence wave receipt.
Never owns: product behavior, test semantics, or whether a failing suite is acceptable.
Targeted verification: `make verdict`; `make verify-static-changed BASE=<base>`; `uv run python scripts/rederive.py --check`; `make docs-drift`
Verified ref: `8fdd5eef9` (2026-12-24)
