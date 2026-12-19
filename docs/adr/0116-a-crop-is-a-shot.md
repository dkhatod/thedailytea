# ADR-0116: A crop is a shot the picture offers, not a box the layout forces

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed by the manager (1 Dec 2026; DECISIONS-LOG D78); for the owner to accept.
- **Date:** 2026-12-01
- **Deciders:** owner ("crops as a dynamic way to showcase images … with the upscaler … jaw-dropping"), art director
- **Related:** `docs/art-direction.md` §9 (camera shots from one picture), ADR-0113 (treatments are entries), ADR-0114 (forms
  are candidates), ADR-0094 amendment 04 (the upscaler), `facts/picture_crop.py::safe_crop`, `flow/pick_and_crop.py`, `core/upscale.py`.

## Context

Today a crop is a consequence. The layout picks a box, and the picture is cut to fill it: `safe_crop` takes the largest box of
that aspect about the picture's focus (its centre when no focus is stated). FX3 measured that 47 % of plates lose their
subject this way. A second crop path, `flow/pick_and_crop.py`, chooses poster crops by subject, quiet region and pixels. The
upscaler (`core/upscale.py`, Real-ESRGAN x4) exists but only posters use it.

The owner wants the opposite direction: the crop as a way to SHOW a picture. The Atelier's best pages are made of crops: A1
cuts four camera shots from one cover, A4 is six panels, A5 a filmstrip, v7 a loupe on a dashboard icon.

## Decision

1. **A picture offers shots.** From its facts (subject boxes, faces, lettering, a detail its caption names, its pixels), the
   engine derives a short list of SHOTS, like a film's shot list: `wide` (the whole frame, fitted, never cut), `medium` (the
   subject with air), `close` (the subject tight), `detail` (an eye, a hand, an object, a named detail), `band` (a wide strip
   through the subject's eye line). Each shot states its box, its basis and the pixels it has at a given print size.
2. **Pixels decide what a shot may print at.** A shot whose own pixels fill its print box prints as is. One that needs at most
   the upscaler's ×4 is enlarged (`core/upscale.py`), and its sharpness is measured after the enlargement on the printed crop. If
   it is still soft, that shot is refused at that size, with a reason. The upscaler serves every desk, not only posters.
3. **Forms and treatments ask for shots, not boxes.** A koma wall asks for six shots from two pictures, a loupe for a `detail`,
   an opener for a `wide` or `medium`, a pair for `wide` + `detail`. A form whose shots cannot be had loses (ADR-0114 `needs`).
   No layout cuts a picture the picture did not offer.
4. **One crop path.** `safe_crop` and `pick_and_crop` become readers of the shot list. Their rules (subject whole, lettering
   clear, quiet region, pixels hold, near ties vary) become shot rules.
5. **Trust gates the shots.** When the subject is untrusted (SC1: screenshot, game frame, diffuse mask), a picture offers
   only `wide`, plus `band` and `detail` when lettering or a named detail places them. It never offers an invented close-up.

## Consequences
- Positive: every desk gets camera shots, loupes, strips and panels from one fact. The upscaler becomes a page tool. The page
  never cuts a subject out to fill a box.
- Negative: shot derivation and the upscale-then-measure step cost time per picture. They run at measure time and are keyed by
  the measurement digest (NR1c makes digest drift loud).
- Neutral: SC1 (running) makes the subject trusted or untrusted and adds fit-whole. This ADR builds on it and does not undo it.

## Alternatives considered
- Keep crops as a layout consequence and add special cases per form: every Atelier form would add its own crop code. Rejected.
