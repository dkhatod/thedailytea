# ADR-0142: A page end measures its remaining air

- **Status:** Accepted (owner, 2026-12-06)
- **Date:** 2026-12-06
- **Related:** ADR-0114, ADR-0121

## Context

A text-only News page left a large hole after a cut. Its spotlight needed a picture, while the
rows and briefs forms refused the size of the hole. A 63% hole reproduces the three refusals.
The page kept the hole even though eligible stories could have offered rows.

A foot-anchored band's gap is above it. The chooser previously scored only the fixed air below
that band, while the page-end ration measured the gap above it. A short foot band could therefore
win over a taller offer, although it left more empty room.

## Decision

The style states each form's hole window, maximum rows and the maximum stories a band may print.
The existing rows limit already controls growth; it can state a larger value without a second
limit. The page measures offered rows against the actual hole. It clips the offer to the style's
story maximum and the printable, desk-eligible pool. It never invents or repeats material.

All candidates compare the room left after their measured height, regardless of which edge they
anchor to. The existing style figure bonus and edition variety still express their preferences.
When no offer fits, the page retains its honest fallback; the engine does not force a fill.

## Evidence required

- The reproduced text-only hole accepts measured rows in A4 and phone; a real composed page
  proves the offer survives the edition ration and is not merely a helper result.
- A data-only change to the row or story limit changes the result. A second desk consumes the
  same mechanism. A sparse pool and a picture offer do not cause duplicates or invented stories.
- A reader review at 100% checks the real page. The structured reasons identify the selected or
  refused form. Run the relevant regression checks before review.
