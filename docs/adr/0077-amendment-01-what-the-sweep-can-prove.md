# ADR-0077 amendment 01: the sweep proves a missing reader, not unreachability

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed — needs the owner's acceptance with the code it corrects.)
- **Date:** 2026-11-11.
- **Deciders:** the owner (acceptance); a reviewer reproduced all three cases below (Q101 in `harness-local/answers.md`).
- **Amends:** [ADR-0077](0077-a-name-nothing-calls-is-a-gate.md).
- **Code:** `scripts/check_dead_names.py`, `backend/tests/test_composition_dead_names.py`,
  `TASK-DK0248` (this gate), `TASK-DK0253` (the four names it reported).

## Context

ADR-0077's title and Decision say *"a name nothing calls is a gate"*, and its Consequences claim that what does not count
as a consumer is *"the definition itself, an import or re-export, an `__all__` string, a test, and the dev-only
workbench"*. A reviewer reproduced three cases where the implementation and that sentence disagree, or where the sentence
claims more than an AST inventory can prove:

1. **A local import alone counted as a consumer.** `from module import unused_rule` inside a function, with the binding
   never read, removed the name from the report — the opposite of the stated rule.
2. **A real call through an alias was reported dead.** `from .definitions import target as shortcut` followed by
   `shortcut()` reported `target` as dead. This is the worst failure mode of the three: it invites deleting a live
   function to make CI pass.
3. **A mutual-recursion group escapes.** Two uncalled functions that call each other are external references to each
   other, so neither is reported.

## Decision

**The guarantee is narrowed to what the sweep can establish, and the two implementation defects are fixed.**

- The gate reports a name with **no resolved reference**. It does not claim "nothing can call this".
- **An import is not a reference; a use of the bound name is.** A local import counts only when the name is read
  afterwards.
- **Aliases resolve.** `from x import y as z` and `from x import y` both bind the use of `y`/`z` back to `y`'s
  definition, in the same module and across modules.
- **Where resolution cannot answer, the report says `uncertain`**, never `dead`: the name appears as a string in a
  **lookup position** — a `getattr`/`setattr`/`hasattr`/`delattr` argument, a dict or subscript key, or a `match` value.
  `uncertain` is printed, not gated. Prose is not a lookup: a name mentioned in a docstring is still `dead`, because
  counting prose would make every name mentioned in a comment uncertain, and the gate would say nothing about anything.
- **`test-only` means "a test refers to it"**, not "the feature is used in production". Keeping it non-gating is a
  **policy choice**; the finding stays printed so the choice is visible.

## Consequences

### Positive

- The gate keeps its value — the three defects that motivated it (`allowed_looks`, the drawer's page copy,
  `plan_sequence`) each had **no reference at all**, which is exactly what it still catches.
- The failure that could delete live code (case 2) is fixed, and the failure that hid dead code (case 1) is fixed.
- `uncertain` is a third answer, so the tool stops forcing a binary it cannot support.

### Negative

- **Unreachable groups are outside the gate**: a mutual-recursion pair, a function whose only caller is itself
  unreachable. Proving unreachability needs whole-program analysis, which this is not.
- A name reachable only through a string is invisible; that is stated rather than discovered later by a reviewer.
- The ADR's title is now slightly larger than its content. It stays, because a title is a name, not a proof — and this
  amendment is the sentence that follows it.

### Neutral

- The scanner remains useful as a **triage** tool even where the gate says nothing: its register lists `waiting` names
  with the task that owes them, which is how `plan_sequence` and `table` were found.
