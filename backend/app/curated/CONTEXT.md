# Subsystem: curated — the editorial engine, staged by newsroom role

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/curated/contracts/` · `backend/app/curated/facts/` · `backend/app/curated/editor/` · `backend/app/curated/typeset/` · `backend/app/curated/flow/` · `backend/app/curated/critic/` · `backend/app/curated/styles/` · `backend/app/curated/errors.py` · `backend/app/curated/dev/`

## Key contract/invariants
- The directory name is the stage's role: contracts describe the four shapes, facts read one item, editor chooses the edition, typeset measures text, flow pours pages, critic reports defects; `backend/app/curated/styles/magazine/` is designer data, not code.
- The engine is procedural and deterministic: same facts + editorial plan + style -> same page plan bytes. It is specified by `docs/adr/0088-the-curated-engine.md` (with amendments) and the live stage contract in `docs/composition-engine.md`; `docs/curated-edition-design.md` is a November proposal, not a contract.
- A failure is one type, `backend/app/curated/errors.py::Refusal` (a `ValueError`); callers catch it, never an internal error list. A choice's reason is the type `backend/app/curated/contracts/common.py::Reason` (the reasons contract itself is `AGENTS.md`'s).
- Enforceable boundaries for this directory live in `pyproject.toml` `[tool.importlinter]` (the curated contracts) and `harness/harness.toml` (the gated curated doc trigger and the seam check); they are read there, never restated here.

## Call/data flow
- `backend/app/services/curated_compose.py` owns the product path: a paper's scoped pool -> `facts.build_facts` -> `editor.edit` -> `flow.book.compose` per declared frame -> `critic.critique` -> `edition_writer` stores the plans.
- `backend/app/curated/dev/` holds the review/measurement fixtures, not shipping behaviour.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q`
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- `backend/app/curated/flow/` is the largest stage (176 tracked files, 141 top-level entries) and names some files after shapes rather than roles; splitting `backend/app/curated/` and renaming lie-named files is deferred until the land queue drains.
- A style row or measured constant in Python is a gap, not a precedent; check `docs/composition-engine-gaps.md` before adding one.
