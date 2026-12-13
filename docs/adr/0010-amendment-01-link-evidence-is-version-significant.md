# ADR-0010 amendment 01: link evidence is preserved, and it is version-significant

- **Status:** **accepted by the owner** (2026-11-11), on the decision and its reasoning together. The code lands with
  `harness/tasks/active/TASK-DK0273-link-evidence-is-preserved.md` (retired; in git history); `backend/app/plugins/` is a **gated** doc trigger
  (`harness/harness.toml`), so the amendment merges in the same change as the parser work.
- **Date:** 2026-11-11
- **Deciders:** owner (the rule), agent (the trace and the tests)
- **Amends:** ADR-0010's body-extraction decision, specifically *"Inline formatting (bold, italic, links) is flattened to plain
  text: link URLs are dropped in the MVP"*. Everything else in ADR-0010 — structured blocks, transparent wrappers, the
  500-character summary — stands.
- **Related:** `harness/tasks/active/TASK-DK0273-link-evidence-is-preserved.md` (retired; in git history); ADR-0010 §"Consequences"; `docs/plugins.md`;
  `backend/app/composition/versions.py` (`STABLE_FIELDS`, `content_hash`, `CONTENT_HASH_VERSION`)

## Context

A newsletter's opening paragraphs were printing as story prose. They are promotional link lines — three "…is here." lines,
a subscriber pitch, "Give a gift subscription" — and the engine cannot tell them from sentences, because the parser drops
every anchor: `_BlockBuilder` treats `<a>` as transparent and emits the anchor's text inside the paragraph. The existing
`LINK_LINE` rule does not help: it is a text regex for several names separated by `|` or `·`, and it never reads an href.

Two facts make preserving anchors a decision rather than a repair:

1. `content_hash` hashes `STABLE_FIELDS`, and `body` is one of them. A nested link record changes the hash; changing only a
   link's `href` changes it again. `should_insert_version` inserts when the hash moves, so a re-fetch of a text-identical
   article would mint a new item version the first time link evidence appears — and again if a target rotates.
2. The drop is not an accident. ADR-0010 decided it, in writing, for the MVP. Reversing a written decision needs a written
   reversal, not a commit message.

## Decision

**Preserve the link evidence in `body`, inside the hash, and accept the version churn it causes.**

- A block keeps its text exactly as it prints today, and carries its link evidence beside it: the target as captured, the
  anchor text, whether the block is nothing but the link, and the inline position.
- **The original href is stored unmodified.** No query string is stripped, no target is normalised.
- **Link evidence stays inside `content_hash`.** It is not added to an exclusion list, and `STABLE_FIELDS` is not widened
  with a "not versioned" carve-out for it.
- **Link presence is unclassified.** Capturing a link does not authorise excluding the block, labelling it promotional, or
  changing what prints. Suitability is a separate decision on this evidence.
- **`CONTENT_HASH_VERSION` is not bumped for this.** The hash *schema* does not change — `body` was always hashed, and the
  payload now says more. A bump is reserved for a change in what is hashed; `TASK-DK0273` records the reasoning and tests
  the real ingest path, not only the hash function.

## Why not the alternatives

**Excluding link evidence from the hash.** A text-identical re-fetch would then produce no new version, so the stored item
would keep its old version — without the newly captured evidence. Every later suitability decision would read stale data,
and the engine would be quietly deciding on a payload it no longer captures.

**Stripping every query string.** A query parameter can identify different content, not only a tracking tag. Stripping it
would discard source evidence and could make two distinct targets look identical — a worse error than churn, because it is
invisible.

**A general URL-normalisation policy.** Nothing in hand justifies one. If real feeds later show excessive churn from known
tracking parameters, the answer is evidence-driven: keep the original target, and derive a separately named comparison
value only where equivalence has been demonstrated on that feed.

## Consequences

- **A first re-fetch of an existing item mints one version**, once, and a target change mints another even when the visible
  sentence is unchanged. That is intended: the item's identity is stable, the captured content changed.
- **Today the churn is dev-only.** Nothing is shipped publicly; there is no production archive to disturb. The decision is
  made now so it is not made accidentally by a parser patch.
- **The evidence unlocks a real question.** Block 1–5 of a newsletter can now be inspected as link lines; whether they are
  promotional remains unclassified until a suitability decision is reviewed on this evidence.
- **One acceptance test is a version test**, not a text test: the arithmetic of `content_hash` and `should_insert_version`
  has been fooled before by a payload that looked unchanged.
- **The extractor reads a copy whose anchors are text** (`_links_as_text`, `dd48432`'s successor `d99491d`). Keeping the
  anchor *text* is the same intent as keeping the link evidence, one step earlier: no flag lifts trafilatura's rule that a
  paragraph made only of a link is chrome, and flipping `include_links` regresses inline paragraphs by leaving a gap where
  the tag was. The copy is input only — the plain conversion still reads the real HTML, so the target still arrives as
  evidence. This is the mechanism; the decision above is unchanged.
