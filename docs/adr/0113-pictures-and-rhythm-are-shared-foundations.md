# ADR-0113: A picture's colour, its treatment and a page's rhythm are shared foundations, not desk features

- **Status:** accepted (manager, under the owner's grant; DECISIONS-LOG D60). Built by NR1, then consumed by EV1, YT1 and the
  post-Edition-1 Anime work.
- **Date:** 2026-12-01
- **Deciders:** owner ("build smart: foundations that make the rest easy"), art director
- **Related:** ADR-0094 (picture facts), ADR-0109 (the flatplan is one scored ledger), ADR-0111 (columns are data), ADR-0112
  (the News primitives), `docs/art-direction.md` §9 (the picture is material), `docs/picture-facts.md`.
- **Evidence:** `harness-local/review/eye-2026-12-01/` (v7 and the measurement of two real articles: four findings).

## Context

Edition 1 needs four things that look like separate desk features: the News article's accent from its pictures, new ways to
show a picture (loupe, pair, on-paper, strip, bleed), a YouTube lead frame used as material, and News pages that do not repeat.
Built per desk, each becomes a second copy of something the engine already has:

- `core/picture_quality.py::_palette_of` already measures a picture's `night`, `accent` and `ink` for a dark ground. It votes
  by area times saturation, so outdoor photographs vote for the sky (finding 1), and it has no paper ground.
- `contracts/picture_scale.py::PictureTreatment` and `contracts/block_language.py::EffectCode` are closed, extensible sets.
  Their own docstring says a new treatment is "one vocabulary entry and its renderer".
- `core/subject_mask.py` already finds a picture's subjects; a loupe or a break-out needs a box, not a new model.
- The flatplan (ADR-0109) already scores every page in one ledger; repetition is a score term, not a desk rule.

## Decision

1. **One palette, ground-aware.** `_palette_of` is widened, not copied. It returns, for each picture, `vivid` (the hue at its
   own strength, for marks, rules and fills), `deep` (the same hue at ≥ 4.5 : 1 on the paper, for type) and the existing
   night-ground `accent`. A large low-chroma blue in the upper third is sky and does not vote. No chromatic winner means ink.
2. **One accent resolver, four scopes.** `accent(pictures, words, scope)` chooses the accent for an article (News), a show
   (Anime), a channel (YouTube) and the day (cover). Only story pictures vote (picture kinds, FX2). A colour that the words
   name, and that a voting picture holds, wins. The reason is `{kind: accent, code: accent.named_by_text | accent.from_picture
   | accent.ink, params}`, and the page states the source in words.
3. **A treatment is a vocabulary entry, a fact predicate and a style row.** `bleed`, `strip`, `column`, `plate`, `pair`,
   `loupe`, `on_paper` and `duotone` join the existing sets. A desk's style lists the treatments it allows. The engine picks
   the first one whose predicate the picture's facts satisfy, and it states the reason. A desk never adds a private picture
   layout. Adding a treatment later is one entry, one predicate, one renderer and one test.
4. **Rhythm is a ledger term.** Every placed page carries a shape signature: its primitive, column count and opener kind. The
   flatplan prefers a fitting shape that differs from the neighbouring page's. The judge reports `rhythm.repeat` when two
   neighbours share a signature, with the reason the engine could not change it.

## Consequences

### Positive
- YouTube's lead frame is data rows on the catalogue (bleed or strip), not a YouTube block. The bold Anime page after Edition 1
  adds `break_out` and `camera_shot` as entries that reuse `subject_mask`.
- Every desk gets a measured accent and varied pages from one implementation; a new source gets them for free.

### Negative
- NR1 carries the foundation, so YT1 waits for it. The palette change touches the Watching posters' accent; their tests
  are the oracle that the night ground did not move.

### Neutral
- The prototype `eye.py` in the evidence folder is a study. It is not ported; its rules are.

## Alternatives considered
- **Per-desk features** (a News accent, a YouTube lead block): faster this week, and each later desk pays again. Rejected.
- **A new picture-styling module**: duplicates `picture_quality` and `picture_scale`. Rejected by the "do not write it twice" rule.
