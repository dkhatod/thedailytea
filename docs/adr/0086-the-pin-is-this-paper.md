# ADR-0086 — a pin is this paper, decided by the owner and remembered

> **Expired on 23 November 2026** by the ADR sweep, after the owner retired the previous
> composition direction on 13 November 2026 (`docs/curated-edition-design.md` §13).
> Its owner pin and `Lead.overridden` belonged to the retired composer; the curated edition
> gives the lead to rank and desks. Its stated status below is historical.

- **Status:** expired (was proposed; draft)
- **Date:** 2026-11-11
- **Task:** `TASK-DK0326` (design approved in `TASK-DK0301` §"The pin")
- **Supersedes:** nothing. Amends ADR-0071 §3 (three authorities) with the owner's own reason.

## Context

ADR-0071 gives the paper three authorities: the **material** decides, the **stance** decides, and
the **owner pins**. The first two are implemented and record why they decided. The third was a
name: `pinned-by-owner` existed in the docs as a *block* reason, and nothing in the engine accepted
an owner's decision about an edition.

Two questions had no author. **Which story leads** is decided by the sequence's page one, or by the
most-paragraphs heuristic when no sequence was supplied (`contract._choose_lead`, Q103 §1). **Which
stories must print** is decided by the banker: the stories that fit, in ranked order. An owner who
knows the paper wanted story A up front, or that story C must run today, had no way to say so, and
no way for an archived edition to remember that they had.

A setting is a **rule for every edition**. A pin is **this edition's exception**. They are not the
same object, and a slider that reached into the lead would be a second author over the material's
half.

## Decision

1. **The pin is one record.** `{kind: "owner", code: "pinned-by-owner", params: {what, value, at}}`
   where `what` is `"lead"` or `"must-print"`, `value` is the item, and `at` is the edition the
   owner pinned. `at` is required: a record with no edition cannot be replayed by an archive.
2. **The pin is the documented authority.** It outranks the sequence, which may not override it.
   The answer it displaced is recorded in `Lead.overridden` (`{"code": "sequence"|"most-paragraphs",
   "item": ...}`), so an override is a sentence a reviewer reads, never a silence.
3. **The record is bound to the field the pin decided.** The lead's record is `Lead.reason`; a
   must-print story's record is on the page that prints it (`pages[].pins`). Nothing is asserted
   beside the field it decided.
4. **A pin that cannot be honoured refuses with both names.** `PinRefused` carries the pin and what
   the material offered (the held record with its cost, or the stories that printed instead). The
   plan does not fall back to "the material decided", and it does not hold the story quietly.
5. **A must-print story is reserved before the material fills.** Ranked order is lead, then the
   pinned stories in the owner's order, then everything else: a story placed last gets what is
   left, which is the same defect as holding it.
6. **No pin, no record.** A settings mapping with no `pin`, or a pin that names nothing, decides
   nothing and records nothing. The no-pin contract is byte-identical to the one this engine
   printed before (proved by digest in `tests/test_composition_pin.py`).

The mechanism lives in `backend/app/composition/intent/pin.py`; the record it produces is
`backend/app/composition/intent/lead.py`. The contract states it; it does not decide it.

## Consequences

- A paper can now print what its owner meant, and a stranger can read *why* it printed.
- The composer reads the pin from the paper's setting (`profile.layout["pin"]`). A refused pin is
  `PinUnsatisfied` — **not** an `IntentRefused` — so it does not take rung 2's legacy fallback: no
  edition is written and the refusal names the story by its title (`TASK-DK0333`). An engine
  failure still falls back exactly as before; the two are separate types because one `except` on a
  shared type is how a pin became a paper that quietly lacked it.
- **What a pin still cannot do:** it cannot override the stance (`voice.py`, `stance.owner-pin` —
  a follow-up), name a page (`pages[].role` beyond what roles already decide), pick a device, or
  change media. It decides the lead and the stories that must print, and nothing else.
- **The pin is written the same way the pin is read.** `pin` is a schema-3 layout key, and
  `validate_layout` refuses or accepts it by asking `intent.pin.read_pin` — one author of the shape,
  so a setting a save accepts is a pin the composer can honour. A pin with no `at` and a pin with a
  key no reader honours are both refused at the surface, by name, before a paper is planned.
- The validator was at its line ceiling (587/587), so this ADR needed a split before a line could be
  added: `services/layouts` is now the **rules** and `services/layout_store` is the **store**
  (`get_layout`, `set_layout`). The one importer, `api/v1/layouts.py`, names the store.
