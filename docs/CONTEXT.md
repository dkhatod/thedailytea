# Subsystem: docs — intent, contracts, decisions and the harness standard

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `docs/README.md` · `docs/decision-guide.md` · `docs/adr/` · `docs/harness/` · `docs/archive/` · `docs/agent-context/` · `docs/mockups/` · `docs/concepts.md` · `scripts/concepts.json` · `docs/schema.md`

## Key contract/invariants
- `docs/README.md` is the topic map: start at "Start by task", then read the governing contract, then the current consumer in code. Docs record intent and past choices; source and tests establish what happens today, and a gap is described rather than promoted.
- One owner per fact: link instead of copying. Where a page's frontmatter carries `governs:` paths and a `verified:` day, `scripts/check_doc_freshness.py` ages it against what it governs; a page without them is reported unverified rather than assumed fresh, and most of `docs/` is — the sweep prints the count. Headings are kept by `scripts/check_doc_headings.py` with decisions in `scripts/doc_heading_allows.toml`; code is cited as file plus symbol with `::` (see `docs/README.md` conventions and `scripts/check_doc_citations.py`).
- `docs/adr/` holds decision records (template `docs/adr/TEMPLATE.md`); `docs/harness/` holds the engineering standard (`docs/harness/HEAD.md`, `docs/harness/MAP.md`, `docs/harness/WORKLOG.md`); `docs/archive/` and "Expired" tombstones are history. A deleted doc's archive is git.
- `harness/harness.toml` owns the `docs/` doc trigger (`gated`). Generated pages (`docs/schema.md`, `docs/concepts.md`, `scripts/concepts.json`) are written by their tools, never hand-edited.

## Call/data flow
- A task picks one row in `docs/README.md`, opens the governing contract (often an ADR + its amendments via `docs/decision-guide.md`), then follows the pointer to code and tests. `docs/agent-context/README.md` maps a directory path to its `CONTEXT.md`.
- Edits to docs move `governs:`/`verified:` debt; `make schema-doc` and `make concepts ARGS=--write` regenerate the two generated pages.

## Tests and commands
- `uv run python scripts/check_doc_citations.py`
- `uv run python scripts/check_doc_freshness.py`
- `uv run python scripts/check_doc_headings.py`
- `make verify-docs BASE=<integration-ref>`

## Known risks or uncertainty
- Expired or stale pages default to delete, not archive (git is the archive); three "Expired." tombstones were deleted by lane `repo-context-layers` on 2026-12-17.
- A page with no frontmatter is printed as unverified, not fatal; do not add a `governs:` block for a directory the page merely names.
