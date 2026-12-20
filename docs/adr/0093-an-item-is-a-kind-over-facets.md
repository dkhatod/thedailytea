# ADR-0093: an item is a kind over facets, and any plugin prints

- **Status:** accepted (owner, 16 November 2026)
- **Date:** 2026-11-16
- **Deciders:** the owner (direction of 16 November 2026, plan §8.0 "Many kinds of data"),
  draft by DK0395 for `TASK-DK0382`
- **Related:** ADR-0088 (the curated engine), ADR-0092 (desks and formats), ADR-0091 (a
  feed fetches its story), `docs/plugins.md` §3 (the item envelope, `length_hint`),
  `docs/archive/curated-edition-implementation-plan-2026-11.md` §8.0, `docs/extension-seams.md` (a
  reserved seam: this document must be accepted before the fact table is extended)

## Context

The owner expects many kinds of data: marketplace finds (eBay, Facebook Marketplace),
today's package deliveries (Amazon), local events near the reader (Partiful: what is on in
the area, no RSVP), Hacker News, and more. The engine must not need a change for each kind.

Today it does. A desktop rule and a format are chosen from the item's **kind** and from
the plugin that made it: `facts.adapters.ADAPTERS` is a table of five plugins, the facts
builder refused any other plugin by name, and the compose service dropped those items with
`no_adapter` before the editor ever saw them. A plugin nobody wrote an adapter for prints
nothing. A desk rule that says "watching" means "an item whose kind is `video`", so a new
video-shaped kind needs a new rule, and a new style needs a new format.

Two smaller failures sit inside the same seam:

- A length is suppressed silently. `facts.words` bounds a stated or counted length, and an
  item outside the bounds gets **no** length with no record of why (DK0393: a 2,496-minute
  PDF and a 550-minute NASA video, both live artefacts).
- A kind carries too much. `ItemKind` says *what an item is to a plugin*, but the paper
  needs to know what it can **print**: text and its length, a picture, a time, a place, a
  price, a status. A package delivery and a restaurant reservation share every printable
  fact and no kind.

## Decision

### 1. An item is a kind over facets

The engine understands a small **closed** set of facets, and an item's **kind** is open and
maps to them. A desk rule, a format and a mode select on facets, never on a plugin's name.

| Facet | What it states | In the contract today |
|---|---|---|
| text and length | a body, its extent, its minutes | `body`, `text_extent`, `length` |
| media | a picture, its kind, its shape | `picture`, `BodyBlock.picture` |
| when and where | an instant and what it is, a place | `when`, `place` |
| price | an amount and a currency | **not yet** (proposed) |
| status and its time | a state a thing is in, and when it holds | **not yet** (proposed) |
| score and discussion | a score, a count of replies | **not yet** (proposed) |
| people and RSVP | who is going, whether the reader is | **not yet**; Partiful ships none (no RSVP) |

The facet set is closed on purpose: a new facet is a contract change and an ADR. A new
**kind** is a plugin's own word and needs neither. The three unimplemented facets are
named here so a later plugin does not invent a field: an item that states a price states it
in `payload.price = {amount, currency}`, a state in `payload.status = {code, at, label}`,
and a score in `payload.score = {value, of, replies}`. No facts field is added until a real
source states one.

### 2. Any plugin prints, through the generic adapter

`facts.adapters.generic` builds facts from the item envelope (`docs/plugins.md` §3) for any
plugin with no adapter of its own: the title, url and published time (the builder's own
rules), `payload.summary` or `payload.description` as the deck, `payload.image` as the
picture, `payload.place` or `payload.location` as the place, and `length_hint` as the
length — `{kind: "words", value}` in reading minutes, `{kind: "duration", value}` in seconds
(the earlier `{duration: seconds}` is read too). The kind is the envelope's `type` when
`ItemKind` carries it, and `article` otherwise.

Two rules make this safe rather than a guess:

- **No body.** The envelope states no source text, so the generic item has no body and its
  `text_extent` follows the existing rule (`excerpt` when it has only a summary, `none`
  when it has neither). `editor.modes.mode_of` gives a bodyless item a **notice**, so a
  generic item can never print as an article.
- **The fallback is a fact.** `ItemFacts.generic` is true, and the row states the reason
  `{kind: "limit", code: "facts.generic"}`. A reader of the record can tell a thin item
  from a thin source.

`curated_compose` no longer drops an item for its plugin id: the builder decides, and only
an item that states no title (or no maker and no source name) is left out, with `facts`.

### 3. An impossible length is a fact, and never a feature

When `facts.words`' bounds suppress a length, the item carries `length_issue =
"implausible"`: a count outside `MAX_READING_MINUTES`, or a stated duration outside
`MAX_STATED_MINUTES`. The paper never gives such an item room — it is not a feature, not
the lead, and not `_one_brief`'s exception — so no sitting, desk share or page rests on a
number nobody can use. It prints as a rundown row that states `{kind: "limit", code:
"length.implausible"}`.

`EditorialPlan.rundown_reasons` is the place a held-back row states why. Only rows may
carry one, and only a `limit` reason: a row the edition simply ran out of room for needs no
excuse, and the validator says so.

### 4. State is not reading

A delivery, a reservation, a parcel in transit is a **status with a time**, printed at a
glance in a briefing-like format ("At a glance"), never a feature and never a story. The
rule is the facet, not the plugin: an item whose only facts are `status`, `when` and a
score can be a row and nothing else. Formats that print state are the ones that state so in
the style (ADR-0092 rule 4); the selector never features a bodyless item beyond a notice.

### 5. Partiful is local events

A Partiful listing is an `event` item for the Local desk's agenda: when and where, no RSVP,
no body. It needs no engine change: the events plugin already writes `starts_at` and
`location`, and the generic adapter reads the envelope. The Local desk is selected by the
item's facet (`when.kind == "starts"`), not by its plugin.

## What changes, and what stays

**Changes (this ADR's implementation, step 1–2 of `TASK-DK0382`'s facts lane):**

- `contracts/facts.py`: `LengthIssue` (`"implausible"`), `ItemFacts.length_issue`,
  `ItemFacts.generic`. All defaulted; no stored document lacks them.
- `contracts/editorial.py`: `EditorialPlan.rundown_reasons: dict[str, Reason]`, defaulted
  empty, validated as rows-only and `limit`-only.
- `facts/adapters/generic.py`, and `facts/build.py` no longer refusing an unknown plugin.
- `editor/modes.can_trust_length` gates `can_feature`, and `select._one_brief` applies the
  same rule, so a length-issue item is never a feature.
- `editor/order.row_reasons` fills `rundown_reasons`; `plan.py` and `desk_plan.py` pass it.
- `services/curated_compose.py`: the `no_adapter` gate is gone.

**Stays:** `ItemKind` and its members, `Length`, `Picture`, `When`, the body block set, the
desk and format contracts of ADR-0092, the style schema, and every adapter that exists.
A plugin's kind is still its own word; the engine now always has a row for it.

**`schema_version` stays `"1"`.** ADR-0088 rule 9 says an additive optional field needs no
bump until step 5 stores a page plan, and that from step 5 on every shape change raises the
version. Every field here is additive and defaulted, no stored plan gains a required field,
and no reader of an older document changes its meaning — so the owner's ruling (16
November 2026) is to keep `"1"` and record the exception here. A field that changes what an
existing document *means*, or a field without a default, still raises it.

## Consequences

### Positive

- A dropped-in plugin prints without an engine change: at worst a rundown row, at best a
  notice. The `no_adapter` refusal and its dead items are gone.
- Desk rules and formats can be written against facets, so a new kind reuses them.
- A suppressed length is reviewable, and an artefact never takes a sitting's minutes.
- The facet list is written down before five plugins each invent their own price field.

### Negative

- A generic item is thin by design: a title, a picture and a link. It earns no room, and a
  reader who wants a story about a marketplace find does not get one from this engine.
- `rundown_reasons` is a second per-item reason map beside `desk_reasons`; a later model may
  want one map of reasons per item.
- The three unimplemented facets (price, status, score) are named but not enforced, so a
  plugin that writes them today is read by nothing.

### Neutral

- `facts.generic` and `length_issue` reach the record only; the composer prints the reasons
  through the style's `reason_text` once a style states a sentence for each code (a
  styles-lane change, not this one).

## Alternatives considered

- **A `notice` kind, or one kind per plugin.** Rejected: kind would still carry what the
  paper prints, and every new plugin would need a desk rule and a format.
- **Implement the facet table now** (price, status, score). Rejected: no source in hand
  states any, and a field nobody writes is a guess (AGENTS.md, "Expose a choice as a
  setting only when it changes a perceivable outcome"). The contract grows when a real
  payload states the facet.
- **Refuse a plugin with no adapter but print a bare row from the read API.** Rejected: it
  splits one rule across two layers, and the row would carry no facts to select on.
- **Raise `schema_version` to `"2"`.** Rejected for now: the change is additive and
  defaulted, and the version guards meaning, not shape (see the ruling above).

## References

- `docs/archive/curated-edition-implementation-plan-2026-11.md` §8.0 "Many kinds of data"
- `docs/plugins.md` §3 (the item envelope, `length_hint`)
- `docs/drawing-vocabulary.md` (the generic conventions, and the table this
  ADR replaces with facets)
- `harness-local/agent-workflow/evidence/dk0393/handoff.md` (the two impossible lengths)
- `harness-local/agent-workflow/evidence/dk0395/handoff.md` (the evidence for this lane)
