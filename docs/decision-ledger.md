---
governs: backend/app/services/decision_ledger.py backend/app/services/edition_why.py backend/app/api/v1/edition_why.py backend/app/curated/contracts/edition_response.py
verified: 2026-12-29
---

# The decision ledger

Why a published story is here, in the paper's own words. The ledger is a read-only projection of
stored `{kind, code, params}` reasons, the edition's frozen style and source snapshots, and the
installed style's `reason_text` and `options`. It calls no model, composes no page, reads no item
content and writes no row.

## Read it

`GET /v1/editions/{id}/why` answers one edition this reader owns: its frozen identity, the
style wording basis, the rules in play, and one entry per printed item with its stored reasons,
source facts and typed gaps. Another reader's or unknown edition is 404, never 403. The answer is
private, carries a weak ETag and answers 304 on a matching `If-None-Match`.

`POST /v1/papers/{id}/editions/preview` carries the same ledger as `why` for the paper it would
print, and still writes nothing. The stored edition read is never recomposed.

## What it says

- Each stored reason keeps its `{kind, code, params}` contract and resolves through the style's
  `reason_text[code].says`, interpolating only the placeholders present in `params`. A missing
  placeholder is a `missing_params` gap with no sentence; a code with no style words is
  `no_style_words`; a malformed entry is `malformed_reason`; an item with none is `no_reasons`.
- `control` names the choice or row that would change a reason, with `control_owner` `reader`
  for the reader's choices (`Time`, `Lean`, `Articles`, `Medium`, `Favourites`) and `author` for
  every style or editor row. `rules.controls` groups the controls the stored reasons fired;
  `rules.options` lists the installed style's reader options.
- Source facts name their owner: the reader's `label`, the publisher's `stated_name` when the
  frozen snapshot recorded it (`verified: false`), and Tea's own recorded facts (`state`,
  `reason`, `fresh`, `pending`, `owed_pictures`, `paywall`, `next_check_at`). A missing
  snapshot, state, freshness reading or publisher label is a typed gap rather than a guess;
  `state: failed` is `source_check_failed` with the stored `{kind, code}` reason.
- The source is found through the `matched_feed` alias when stored, else through the item's stable
  `source_id` matched against the frozen snapshot. Never by source name or a reused alias;
  snapshot fields outside this projection (tags, config) are never echoed.
- `style.words_basis` is `frozen_style` when the frozen style and pack identity match the
  installed style, `other_style_words` with a gap when they differ, and `unstated` when the frozen
  layout names no style or the style cannot load.

## Limits and next rungs

- The frozen layout records style name, version and pack identity, not the reason sentences. A
  style update therefore changes wording only under `other_style_words`; storing frozen wording is
  a later contract.
- New editions record `stated_name` and the latest fetch status/error code in the source
  snapshot; an older snapshot reports `publisher_label_unrecorded` or `source_state_unstated`.
- `printed` and `matched_feed` currently have no style words, so the ledger reports them as
  `no_style_words` until a data row exists in `words.json`. The reader panel and a proposed-rule
  simulator are followups; no rule grammar, DSL or attention tracking is added here.
