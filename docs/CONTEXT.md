# Subsystem: docs — product intent and contracts

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `docs/README.md` · `docs/agent-context/` · `docs/concepts.md` · `scripts/concepts.json`

## Key contract/invariants
- `docs/README.md` is the topic map: start at "Start by task", then the governing contract, then code.
- One owner per fact: link instead of copying. `scripts/check_doc_freshness.py` ages a page's `governs:`/`verified:`; `scripts/check_doc_headings.py` keeps headings; `scripts/check_doc_citations.py` checks `::` citations.
- `docs/archive/` and Expired tombstones are history; live product docs are current.
- `harness/harness.toml` owns the `docs/` doc trigger. `docs/schema.md`, `docs/concepts.md` and `scripts/concepts.json` are generated; never hand-edit.

## Call/data flow
- A task picks one row in `docs/README.md`, opens the governing product doc, then follows the pointer to code and tests.
- Edits move `governs:`/`verified:` debt; `make schema-doc` and `make concepts ARGS=--write` regenerate.

## Tests and commands
- `uv run python scripts/check_doc_citations.py`
- `uv run python scripts/check_doc_freshness.py`
- `make verify-docs BASE=<integration-ref>`

## Known risks or uncertainty
- Stale pages default to delete (git is the archive); no frontmatter means unverified, not fatal.
