# ADR-0077: a name nothing calls is a gate, not a finding

- **Status:** **accepted by the owner** (2026-11-11). Acceptance is not implementation: the gate and the
  7-name triage are in `92348f3`; the four names it reported outside the audit's scope are `TASK-DK0253` —
  three deleted, and `page_measure.pointer_headline` wired, because it was the right rule with no caller
  (it is what makes a pointer's headline two lines; `TASK-DK0253`) — and the sweep's known blind spot (a
  name reached through a string) is stated above.
- **Date:** 2026-11-11.
- **Deciders:** the owner (acceptance); the S1/S2 work and the decision audit (drafting).
- **Related:** TASK-DK0248 (this gate), TASK-DK0237 (`docs/studies/composition-decisions.md`, the audit that
  found it), TASK-DK0247 (the register half), TASK-DK0253 (the names this gate reported), ADR-0073 (the printed
  page is the witness), ADR-0072 (build alongside).
- **Code:** `scripts/check_dead_names.py` (run it as `uv run python scripts/check_dead_names.py`), `backend/tests/test_composition_dead_names.py`.

## Context

Three review rounds in one night found the same defect in three layers:

- `looks.allowed_looks` was defined, exported, and **called by nobody**, so a Spotify track could print as a
  story while a table said it could not;
- the plan's page-level `devices`/`structure` were a second, poorer copy of the edition's verdict, and the
  debug drawer read the copy — labelling printed devices "withheld";
- `pages.plan_sequence` had **no caller outside tests**, so every real paper fell back to front/reading/close
  and the sequence's decisions were never measured.

Each was a rule that exists and is not consulted. In a green suite, that is indistinguishable from a rule that
does not exist. A reviewer found all three by reading; the audit that followed found eleven more, plus four
outside its own scope.

The cause is structural rather than careless: this repo builds data (`LOOKS`, `allowed_looks`, register rows,
stance tables) faster than it wires it, and nothing checks the wiring.

## Decision

**A module-level `def`/`class`/`Final` in `backend/app/composition/**` must be read by something outside its own
definition, or say in one register row why it is not.** The check runs in CI and exits non-zero on an
unregistered name.

The rule separates four findings a text search conflates:

| finding | meaning | treatment |
|---|---|---|
| `dead` | nothing can call it | **gated** |
| `test-only` | only tests read it | printed |
| `public` / `waiting` / `frozen` | a one-line reason: a package surface, a caller that exists in a named task, or a file another task holds | register row |
| satisfied row | the name was wired or deleted | prints `REMOVE`, does not fail |

What does **not** count as a consumer: the definition itself (recursion is still dead), an import or re-export,
an `__all__` string, a test, and the dev-only workbench. A local import counts; a module-level one does not.

The sweep parses (never imports, never executes): ~0.7 s for 524 files.

## Consequences

### Positive

- The class that produced three defects tonight cannot ship silently again.
- The register turns "we audited it once" into "a rule with no consumer is reported", which is the same shape as
  the vocabulary register — a controlled vocabulary, applied to behaviour.
- The triage is honest: a dead name that is *frozen* behind another task is named as such rather than deleted
  into a conflict.

### Negative

- It cannot see a name reached through a string (`getattr`, a dict key). The gate proves absence of a *static*
  reader, not absence of every use.
- It covers `backend/app/composition/**` only. The pre-composer modules (`walk.py`, `arrange.py`, `split.py`) are
  inside today, but the frontline readers are not, and a widened path would need its own triage.
- It found 35 names at `HEAD`, of which five were deletions and six were wiring gaps. A gate that opens with 35
  findings needs a triage budget, or the first session after it lands is spent on the gate instead of on the
  engine.

### Neutral

- Plain module constants are **not** swept: the `isupper()` branch adds ~10 names and doubles the triage. A sweep
  earns its scope from a defect it found; when one appears in a bare constant, widen then.
- `backend/app/composition/` is a `gated` doc trigger, so a names-only deletion fires it too. This ADR is the
  answer to that firing, and it is worth writing precisely because the rule is new.

## Alternatives considered

- **Leave it to review.** Rejected by the evidence: three reviews found three instances, and the audit found
  eleven more without a reviewer.
- **Let the type checker do it.** Pyrefly proves a name is *typed*, not that anything calls it; every name in this
  ADR's list would pass a type check.
- **Delete anything unused automatically.** Rejected: `SUPPORTED_KINDS` was dead and *should* be dead, while
  `plan_sequence` was live code waiting for its caller. A sweep that deletes cannot tell them apart.
