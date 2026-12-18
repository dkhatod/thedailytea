# ADR-0196: a `CONTEXT.md` states only what a gate pins or points at the owner

- **Status:** accepted
- **Date:** 2026-12-17
- **Deciders:** owner, manager
- **Related:** `AGENTS.md` ("A defect seen twice signals a missing foundation. Record an ADR before a
  third fix"), `docs/agent-context/README.md`, `docs/agent-context/TEMPLATE.md`,
  `scripts/tests/test_agent_context_layers.py`, `harness-local/agent-workflow/reviews/repo-context-layers.json`,
  `harness-local/agent-workflow/reviews/repo-context-layers-pass2.json`

## Context

Two blind reviews in a row found prose in the eight `CONTEXT.md` files that the tree contradicts:

- pass 1: "core imports no repository"; "every tunable is a row in `tools.json`"; "the model row names
  file, checksum and runtime budget"; "changes the hash in its test"; "Repositories never call
  services, APIs or features";
- pass 2: four blockers in `backend/app/core/CONTEXT.md` and `backend/app/repositories/CONTEXT.md`
  that pass 2's own rewrite widened (`core` imports `app.repositories` in `core/auth/`;
  `tools.json` holds only the matting rows, the picture weights' digests live in
  `scripts/fetch_core_models.py::MODELS`; no `backend/tests` file holds a weight SHA-256; the
  `Repositories are reached through services` contract forbids `app.api` only), plus a paraphrase of
  the reasons contract that the phrase deny list cannot see by design.

The gate can only pin paths, headings, targets and an exact phrase list; it cannot read prose against
the code. So each pass fixed the sentences and the next pass found new ones: the missing foundation
is the licence under which a `CONTEXT.md` may make a claim at all.

## Decision

**A `CONTEXT.md` states only claims a mechanical gate pins — paths, headings, the `ROOT_OWNED` deny
list, Makefile targets — or that point at the owner of the fact — a module constant,
`pyproject.toml` `[tool.importlinter]`, `harness/harness.toml`, `scripts/fetch_core_models.py::MODELS`,
the test file. It makes no prose claim about a boundary, a tunable, a hash or a test unless the gate
pins that claim.**

Concretely, for this directory and every future layer file:

1. **Boundary claims** quote or name the contract and its owner (`pyproject.toml`
   `[tool.importlinter]`, `harness/harness.toml`) — never a summary of what the layer does not
   import. If an exception exists in code, name it or drop the sentence.
2. **Tunables, hashes, file inventories** name the table, constant or script that owns them; a
   `CONTEXT.md` does not restate a value, a digest or a count that rots when the owner changes.
3. **Root rules** (`AGENTS.md` "Non-negotiable contracts") are pointers, not paraphrases; the
   `ROOT_OWNED` deny list is a backstop, not the rule.
4. `scripts/tests/test_agent_context_layers.py` holds the mechanical half over every `CONTEXT.md`
   **and** the index `docs/agent-context/README.md`; the index carries the rule and links here.

## Consequences

### Positive

- A reviewer no longer has to trust a prose summary of a boundary: the contract or the constant is
  named, and the tree can be checked against its owner.
- The layer file stays a route (path -> governing doc -> enforceable config), which is the shape
  `docs/agent-context/README.md` claims for it.

### Negative

- Some readable explanation moves out of the `CONTEXT.md` into the owning doc or module: the file
  becomes terser and sends the reader to the owner in one extra hop.
- A claim that is true today but owned by nothing has to be dropped or given an owner; there is no
  place in a `CONTEXT.md` for a well-meant summary nobody can gate.

### Neutral

- No code, contract or import-linter rule changes: this is a documentation rule with one mechanical
  backstop (the deny list extended to the index).

## Alternatives considered

- **Fix the sentences again:** rejected — two passes did that and each review found new false prose;
  `AGENTS.md` requires the ADR before a third fix.
- **Extend `ROOT_OWNED` into a prose checker:** rejected — a gate over natural language would either
  miss paraphrases (as it does now) or forbid accurate facts; the rule is a licence, the gate is a
  backstop.
- **Delete the `CONTEXT.md` files:** rejected — the route from a path to its governing doc and
  config is the value of the layer; the trim keeps that and removes only claims with no owner.

## References

- `AGENTS.md` — "A defect seen twice signals a missing foundation. Record an ADR before a third fix."
- `docs/agent-context/README.md` — the convention and the layer table.
- `scripts/tests/test_agent_context_layers.py` — the mechanical gate.
- `harness-local/agent-workflow/reviews/repo-context-layers-pass2.json` — the 4 blockers and 7
  followups this pass closes.
