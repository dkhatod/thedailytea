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
