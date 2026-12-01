# ADR-0089 amendment 21 — the measured picture palette and the ordered ground

Status: accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed with the ANIME LOOK round-2 patch. Supersedes nothing; adds to ADR-0088
amendment 18.

## Decision

1. A decoded picture states a `PicturePalette` (`night`, `accent`, `ink`, `chroma`) measured
   from one quantised copy of its own pixels. The measure takes the coolest dark saturated
   hue as the night so a warm sky still yields a nocturne; contrast floors keep accent and ink
   readable on that night. No form id is named in the measure.
2. The facts schema rises to `9`; the style sheets follow it. A payload without a palette
   keeps working: the form's chord falls back to its stated `entry.colour`.
3. A form chooses its ground from typed facts: widest sharp banner, else a wide sharp cover,
   else the entry's own colour field. It states the choice as a structured `art` reason. A
   portrait cover is never stretched into a sky.
4. The arrangement judge chooses lead bands and wall sheets from the day's group count and
   art shape, and states the choice as a structured `art` reason.
5. Feather width, scrim width and side are style values carried as plan marks. The reader
   draws a soft mask and a local caption scrim; there is no department-specific renderer
   branch. The same marks are available to a Film or YouTube route.

## Consequences

- Ingest spends no extra network read: the palette comes from the whole-file decode that
  already measures size, sharpness, focus and the `whole` trio.
- A payload measured before this amendment is decoded again once, because `palette` joins
  the measured keys.
- The one hard edge remains the crossing numeral on a lead page; a gallery sheet marks one
  cover edge instead.
