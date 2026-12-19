# ADR-0121: The page negotiates with its material — the material offers, the layout asks, the choice states why

- **Status:** accepted by the manager on the owner's grant (2 Dec 2026; DECISIONS-LOG D164).
- **Date:** 2026-12-02
- **Deciders:** owner ("extensible, ambitious, dynamic, flexible — a pioneer of its own kind"), art director
- **Related:** ADR-0113 (treatments are entries), ADR-0114 (forms are candidates), ADR-0116 (a crop is a shot; amendment 01
  renditions), ADR-0117 (invariants), ADR-0119 (chart primitive), ADR-0120 (a desk states its page cap), D163 (crop envelope).

## Context

On 1 December three lanes met the same problem in three costumes:

- a **wall of screens** must give each picture a cell whose shape the picture survives (YT0, D163);
- a **picture** must be fetched at the size its printed crop needs (YT1, ADR-0116 am.01);
- a **read's last page** must fill a measured hole from the article's own material, or state its air (NR1e, 2c).

Each was first built as a rule that forces the material: a fixed aspect band, one pinned thumbnail size, a trailing mark the
column may drop. Each failed the same way: the page imposed, the material lost.

## Decision

1. **The material offers.** Every item and picture states, as facts, what it can give and what it must keep: a picture's
   renditions and its crop envelope (subject ∪ lettering ∪ margin); an article's unused pictures, pull quotes and end; a video's
   running time and strength. Offers are data, measured once, keyed by the measurement digest.
2. **The layout asks.** A form states what it needs as a request: a cell of this shape, a box of these pixels, a hole of this
   height.
3. **A negotiation chooses.** One procedure per kind of ask (assign pictures to cells, choose a rendition, fill a hole) picks the
   best offer that satisfies the ask by measured fit, with weights in the style. If no offer satisfies it, the layout changes
   (a cell re-splits, a box shrinks to the picture's aspect, a page states designed air) — never the material by force.
4. **Every choice states its reason** (`{kind, code, params}`, naming the knob and its value), so the colophon can tell the
   reader how the paper was made.
5. **Generality is the test.** A negotiation lands with a knob test and a second consumer (land.sh). When a second lane needs
   the same offer shape, the shape moves to one contract (`contracts/offers.py`) — not before.

## Consequences

- Moodboards, covers, an Anime wall, a Sunday calendar and a Spotify listening wall reuse the same negotiations with data.
- A better model (ML1) changes offers, not layouts: subject, lettering and strength improve everywhere at once.
- The engine's character is fixed: it composes *with* the reader's material, the way an art director works with a
  photographer's contact sheet, rather than pouring material into fixed boxes.

## Alternatives considered

- **Per-form rules** (aspect bands, fixed sizes). Rejected: each new form re-learns the same lesson and forces the material.
- **A general constraint solver now.** Rejected: three small negotiations with one shape of reason are enough; a solver is
  adopted only if a fourth negotiation cannot be written simply.

## Amendment 01 (2026-12-14, accepted by the manager): a picture the run cannot serve is absent material

The 1 December review found two pages of the 2026-12-01 edition printing a dashed
`NO PICTURE` frame — a third of the cover (646 × 363 px of a 794 × 1123 page) and a column
frame on page 25 — for photographs the day states and measures perfectly well. The rehearsal
shoots offline from a warm picture cache, and a file that cache does not hold was still printed
as a frame, because nothing told the composer the file was not there. §3 of this ADR already
covers the case ("if no offer satisfies it, the layout changes"); the material simply never said
it had nothing to offer.

- **The run states what it cannot serve.** One input, `compose(cannot_serve=...)`: the picture
  addresses this run has no file behind. It is compared by *picture identity*, never by address
  (`contracts/renditions.identity` normalises a host's width directive), so a page printing
  `…w_431…` and a cache holding `…w_1456…` agree about the photograph. `contracts/absence.py`
  applies it: every picture whose identity is in the set is refused with `missing_file`, the
  code ingest already writes for a file it could not fetch, and it is applied to the item's own
  picture **and** to its body copies, because the body copy is what promotes back into the lead.
- **No negotiation was added.** Every consumer that already answers a refused picture answers
  this one: the cover drops `picture-lead` and takes its type front (`covers.json`'s
  `cover-lead-type`/`cover-lead-type-sections`, which print `cover-big-title` and a deck), a plate
  or a column picture drops out of the pour and the words take the measure. The pictured paper is
  the paper it was: with an empty set the pool is returned item for item, and the compose cache
  key is unchanged.
- **The choice states why, in the material's own kind of reason.** `Reason.kind` gains
  `"material"`, and a withdrawal states `material.picture.absent {item, url}` once per item, on
  the plan's `findings`, so the colophon can say the page is text-led because the lead's picture
  could not be served. This is an additive member of a closed literal: no `SCHEMA_VERSION` bump,
  the same class of change as `"accent"` in `c8cd134c` (the literal gained a member, the version
  did not move, and every stored plan still validates).
- **The diagnostic stays where a developer reads it.** `page_png` and the reel still count and
  name every uncached picture they shoot (`pictures 0/1 drawn`, `broken 1`, the address's hash).
  What changed is that the *page* no longer prints it: an absent picture never becomes a
  placeholder, a grey box or a caption that pretends, and the reader never sees the count.
- **Where the absence is read.** In the rehearsal it is the shooter's warm picture directory,
  read by `scripts/edition_reel/served.py` against the plan's own printed addresses, and the
  day is composed a second time with them withheld (a warm cache composes once). It is not
  written into the corpus or its measured overlay: an overlay is a *measurement record* shared by
  every lane and hashed into the compose key, so a warm and a cold cache of one day would read
  each other's paper — a false A/B, and one that restores the withdrawn picture through the body
  copy.
- **Consequences.** A night whose pictures are not all in the cache now prints a *different
  paper*, not a broken one, and the difference is stated as data. The shooter's per-run ceiling
  is one extra compose per day, paid only when something is missing.
