# Composition card: landing and derived pins

Question it answers: What proves a composition change may land, and who owns generated evidence?
Entry point: `Makefile::verdict` (the merge question read from the lake), `Makefile::verify-static-changed`, and `scripts/rederive.py`.
Consumes / produces: branch diff, commit sha and recorded test evidence -> verdict exit status, static checks, regenerated pins, concepts and `evidence/context-map.json`.
Never owns: product behavior, test semantics, or whether a failing suite is acceptable.
Targeted verification: `make verdict`; `make verify-static-changed BASE=<base>`; `uv run python scripts/rederive.py`; `uv run python scripts/context_map.py --check`
Verified ref: `cb464fdb0` (2026-12-20)
