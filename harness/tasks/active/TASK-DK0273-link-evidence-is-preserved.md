---
id: TASK-DK0273
title: "Link evidence is preserved, and a link is not an advertisement"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A source anchor's structure survives extraction far enough to be **inspected**, and the record can say what it saw and
where it stopped. A link is **not known to be** an advertisement: this task classifies nothing, and writes no rule.

## Non-goals

- **No classification.** Blocks are not marked promotional, not marked not-promotional, and no suitability rule is
  authored here. "Unknown" is the answer this task produces.
- **No payload change until the version question is decided** (see Blockers). `body` is inside `STABLE_FIELDS`, so a
  nested field changes `content_hash` and can insert an item version.
- No re-freezing `harness-local/freeze/`, no item-version backfill, no `-m slow` run.
- No text-phrase stopgap list.

## Definition

**Reading.** The manager claimed the frozen payload keeps no `href`, so a link-line rule could not fire. Both halves were
wrong in an instructive way: `_BlockBuilder` treats `<a>` as transparent and drops the target, **and** the existing
`LINK_LINE` rule is a text regex for several names separated by `|` or `·`, so preserving anchors would not have made it
fire either. Meanwhile **accepted ADR-0010** (`docs/adr/0010-full-text-articles-body-blocks.md`, "inline links are
flattened… link URLs are dropped in the MVP") makes this a change to a decision, not the repair of an accident, and
`backend/app/plugins/` is a **gated** doc trigger.

**Assumptions.** (1) Evidence first: keep what the source said, decide later. (2) Existing frozen material cannot acquire
anchors without re-extraction, so it is a *report*, not a recovery. (3) A new field inside `body` is version-significant
until proven otherwise: `content_hash` hashes `STABLE_FIELDS` including `body`, and `CONTENT_HASH_VERSION` exists to make
that a deliberate choice. (4) The dev database has never held a public archive, so the blast radius today is small — the
decision still has to be made before a re-fetch silently mints versions.

**Ambition.** Goal beyond the goal: the engine can *show* the evidence behind a suitability call instead of inferring it
from prose shape. What a top practitioner would do: separate observation from judgment, price the versioning consequence
before writing a byte, and demand counterexamples before any rule exists.

**Rewritten ask.** Trace an anchor from source HTML through the parser, the payload, the frozen snapshot and the
contract; report exactly where it stops; measure what preserving it would do to `content_hash` and to version insertion
with the real code path; and write the decision the owner must make, with its options and costs. Change no payload.

**Falsifiers.** (1) The trace names each frontier and states, per frontier, `intact` or `lost at <function>` — for existing
frozen material, `lost` is the expected answer and must not be reported as recoverable. (2) A test drives
`content_hash` and `should_insert_version` with two payloads that differ only by link evidence, and reports the hash
change and the insertion decision. (3) The three counterexample payloads (inline citation, article link, linked heading)
are reported **unclassified**, and no code asserts a promotional meaning. (4) Nothing under `backend/app/plugins/` is
changed, or the change is reverted and named.

**Shape, if it is ever built** (state in the report, do not implement): multiple links in one paragraph, a relative URL,
nested inline markup inside a link, a linked heading, two links plus punctuation, a link plus a full stop. None of those
may acquire a promotional meaning from a `standalone` flag.

## Evidence plan

- **Consumer and outcome:** the block payload the contract reads; a later suitability decision, made on evidence.
- **Plausible failure:** a field added "to preserve evidence" that silently changes version identity, or a `standalone`
  flag that turns "a paragraph containing one link" into "an advertisement".
- **Falsifier:** the real `content_hash`/`should_insert_version` path, and the four trace frontiers.
- **Valid case that must pass:** the parser's own reproductions (all-link paragraph, inline link) show the drop today.

## Plan

1. Reproduce the drop with both parser cases.
2. Publish the four-frontier trace in `## Artifacts`.
3. Run the version-hash investigation with the real insertion path; write the options and costs.
4. Stop. The payload change, the ADR-0010 amendment and the version rule are decisions for the owner.

## Progress

- 2026-11-11: opened as "preserve the anchors"; narrowed twice on review — first to evidence-only (no rule), then to
  **trace-only**, when the reviewer showed `content_hash` covers `body` and ADR-0010 already decided the drop.

## Recall

- ADR-0010: inline link URLs are dropped in the MVP — an accepted decision, so preserved links need an amendment.
- `harness/harness.toml`: `backend/app/plugins/` and `backend/app/fetch/` are **gated** (draft an ADR; a human merges).

## Artifacts

- <fill: the two reproductions, the four-frontier trace, the hash/insertion table>

## Claims

<!-- Each claim: a sentence, then the evidence. No claim without a command. -->

## Blockers

- **Decided by the owner before any payload change:** is link evidence version-significant? Options — be excluded from
  `STABLE_FIELDS` (never mints a version, needs `CONTENT_HASH_VERSION` reasoning); be included (a first re-fetch mints a
  version, and a rotating tracking URL mints more); or normalise volatile targets (strip query strings) so only a real
  link counts.

## Terminal Status

- IN_PROGRESS

## Verification

- `uv run pytest backend/tests -k "plugin or feed or ingest" -q`
- the hash/insertion test from falsifier 2, with its two payloads and both hashes printed
