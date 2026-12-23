# Edition 1 showcase — the engine on one real day

These are not mockups. Every page here was composed and rendered by the engine on the branch this
directory ships with, for one real corpus night (**2026-12-02**), with no hand-tuning.

| File | Page | What to look at |
|---|---|---|
| `01-cover.jpg` | 1 | Masthead scale, one dominant picture, one lead line, a reading time, and an "Also today" index that is a list, not a second contents. |
| `02-contents.jpg` | 2 | Four numbered desks with true page numbers, one line of reading minutes, the quiet-day note, then the day's weights as bars. One cast only — the cover's. |
| `03-news-lead.jpg` | 3 | A News lead with kicker, display headline, byline/source/minutes, a deck, and a drop cap into whole paragraphs. |
| `04-atelier.jpg` | 17 | The Anime desk's designed page: the show's matte cut-out with the figure crossing its frame, the episode numeral behind her, the native title set vertically as a full-height spine, an episode box, a halftone panel. |
| `05-youtube-wall.jpg` | 19 | The YouTube wall: 11 screens, one stated total for the whole wall (`3 h 54 min`), a channel/time line under each screen, and rows that vary instead of a uniform grid. |
| `06-youtube-wall-2.jpg` | 20 | The wall's second page — the same instruments, different row rhythm. |
| `07-more.jpg` | 21 | More as an index: numbered rows grouped by source, title and minutes, length tiers kept as type, and no thumbnail too small to read. |
| `08-colophon.jpg` | 23 | The back of the book closes quietly: credits, the palette, and the paper's own reasons. |
| `09-atelier-phone.jpg` | 31 (phone) | The atelier re-composed for a narrow frame: the same idea, one column, the spine kept. |
| `10-youtube-phone.jpg` | 34 (phone) | The wall on a phone: eight screens plus a three-frame band, every channel word legible at the declared floor. |

## Provenance

```
day        2026-12-02 (real corpus night, measured overlay)
command    uv run scripts/page_png.py --day 2026-12-02 --frames a4,phone
frames     A4 23 pages · phone 40 pages
pictures   0 broken; every printed picture resolved from the warm cache
engine     529da178 (this branch's parent before the docs commit)
```

Re-render them with the same command on any tip; if a page changes, that is a regression against
these floors and the reference table in `../references/README.md` says what must not be carried
forward.

## What these pages do not prove

The critic still reports, on this same A4 set: 8 `once` findings (an item printed on more than one
page — the print-once placement seam is not landed), 12 `slack`, 7 `number_unkeyed`, 5 `frame`.
The phone frame is heavier: 109 `type` and 42 `slack` findings. The legacy composer was deleted
(ADR-0088 amendment 38); its pipeline is not part of this showcase.

Those are named in `docs/archive/composition-engine-gaps-2026-12.md`, with their code locations.
