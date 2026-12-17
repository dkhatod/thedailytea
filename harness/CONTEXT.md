# Subsystem: harness — imported primitives plus the registries facts are stored in

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `harness/core/proc.py` · `harness/core/selftest.py` · `harness/bin/harness.py` · `harness/harness.toml` · `harness/selftest.toml` · `harness/parameter_proofs.toml` · `harness/tests/` · `harness/devx/` · `harness/report/` · `harness/README.md`

## Key contract/invariants
- `harness/core/` is a library: imported, never typed at a shell, no argv, no product facts (`docs/harness/MAP.md` owns when a thing moves here). `harness/bin/harness.py` is the engine a lane types (`check`, `scrub`, `corpus`).
- Facts live as data, not prose: `harness/harness.toml` owns seams, doc triggers and capacity rungs; `harness/selftest.toml` owns each instrument's row; `harness/parameter_proofs.toml` and `harness/quarantine.toml` own their registries. Point at them, never copy their rules into a doc.
- `harness/README.md` frontmatter owns `governs:`/`verified:` for `harness/bin/`, `scripts/explain.py`, `scripts/cost.py` and `scripts/defect_replay.py` (not every script the page mentions); `make harness-docs` proves the standard under `docs/harness/` has no second home.
- `harness/tests/` holds the harness's own gates (e.g. `harness/tests/test_named_paths.py`, `harness/tests/test_workflow_contexts_are_valid.py`).

## Call/data flow
- A `Makefile` target or CI job runs `uv run harness/bin/harness.py ...` or `uv run python scripts/...`; the engine reads a registry (`harness/harness.toml`), runs the seam check's command without a shell, and exits with the contract's code.
- `harness/core/proc.py` is the one child-process runner: passthrough status, sentinel 124 on our timeout, one mode, no-start is an exception-shaped `Ran`.
- `harness/report/` is generated evidence (written by `scripts/report.py`), never hand-edited.

## Tests and commands
- `uv run pytest harness/tests -q --durations=10`
- `uv run harness/bin/harness.py check --base <integration-ref>` and the seam form `--fail-on-seam`.
- `make harness-docs`, `make selftest`.

## Known risks or uncertainty
- Editing `harness/harness.toml` can change a gate or a doc trigger; `docs/harness/MAP.md` owns whether a new thing is a make verb, a library module, a view row or a probe.
- A new file under `harness/bin/` is typed by a target or registered; an unregistered one shows up in the reachable/orphan sweep.
