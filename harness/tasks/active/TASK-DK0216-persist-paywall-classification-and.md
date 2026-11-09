---
id: TASK-DK0216
title: "persist paywall classification and refuse paid items downstream"
owner: "Dhruv Khatod"
branch: ""
base: "295a82c0f75c6ce0dbdc3522ddc4e95e60f469e1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

A paid Substack post cannot reach an edition. The paywall classification the plugin already
computes is **stored on the item version**, curation **reads it**, and composition **refuses to
print the body** of anything marked paid. Today the classification exists only inside one
plugin call and is forgotten immediately.

## Non-goals

No new paywall detection method (the archive `audience` lookup stays the source of truth), no
login flow changes, no reader UI. No change to what a *free* post prints.

## Definition

- **Assumptions and readings:** "we should be filtering premium Substack posts" reads as: the
  pipeline must be able to prove, for any item in an edition, that it is not paid — and must
  fail closed for that proof, not open. The alternative reading — the filter already exists,
  so nothing to do — is rejected because `rankers/` and `app/composition/` cannot see the
  classification at all.
- **Questions asked:** none needed — the owner named the policy (paid posts do not print) and
  the evidence is in the code.
- **Beyond the ask:** a *stored* classification turns a per-run lookup into an auditable fact,
  which is what a paywall complaint needs: the edition can say when a source was kept without
  proof (`paywall_unverified`) rather than silently keeping it.
- **Raw material:** `plugins/substack/substack/__init__.py` (`_audiences`, `_is_paid`,
  `include_paid`, the fail-open comment), `docs/adr/0061`, `item_versions.payload` for an
  edition item (keys are `author, body, published_at, summary, title, url` — no paywall field),
  `plugins` SDK `Item`/`ScrapedItem`, and one export of a real edition
  (`scripts/composition_workbench/export_edition.py`).
- **Method and tools:** read the callers first (`rg audience`, `rg payload`), one
  responsibility per module, persist on the item version payload, apply the policy in curation
  and in the composer, prove it with a synthetic paid item and a live-shaped free item.
- **Independent proof:** a fixture paid item must not appear in a composed edition; a source
  whose archive lookup failed must be marked `paywall_unverified` rather than silently kept;
  the edition artifact records the count of verified/unverified items.
- **Rewritten ask:** store the audience the plugin learned on the item version, treat
  `only_paid`/`paid` as ineligible downstream with a structured reason, mark runs where the
  archive answered nothing, and make the composer refuse a paid body even if curation is
  bypassed.

## Claims

<fill when done>

## Artifacts

<fill when done>

## Blockers

<fill when done>

## Terminal Status

NOT_STARTED
