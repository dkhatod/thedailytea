
## `mixed-day.json` — the curation fixture (TASK-DK0338)

Every other snapshot is one long Substack post or a synthetic page, so a critic cannot judge a
*paper*: three long posts do not make a morning. This fixture is a mixed day, invented text only,
one item per thing the paper must be able to do:

| item | what it is | what it exercises |
|---|---|---|
| `item-00` "The gauge and the wall" | a long read with a **1600x420 wide banner**, a portrait picture and 36 paragraphs | the front's plate, a story that spills across pages, a banner wider than the measure |
| `item-01` "Ferry timetable…" | two paragraphs, **no deck** | a short item, and "the source states no summary" where nothing is stated |
| `item-02` "Lamp replacement…" | three paragraphs ending in a **credits line** ("Reporting by … Edited by …") | the credits/notes rule, and a closing note that is not the story |
| `item-03` "Council meeting…" | two paragraphs with a deck | a brief-sized item with its own words |
| `item-04` "Eight minutes…" | a **video with art** (16:9 still) | a media item that prints a picture |
| `item-05` "The bell…" | a **video with no art** | a media item with no picture at all: never skipped for lacking art |
| `item-06` "Six places open before seven" | six one-line entries | a **directory/list** item: many short blocks, no narrative |
| `item-07` "A partial piece…" | two paragraphs, the last one saying the rest is behind a **subscription wall** | a partial source: the paper prints only what it can prove it has |

Build: `PYTHONPATH=backend uv run --project backend python scripts/slice/build.py mixed-day`.
It prints the accounting with no missing blocks. Measured 2026-11-11: **11 A4 pages** (10 with
regions, 1 close), **14 phone pages**, **8 items printed, 0 held**, 36 of 38 blocks printed (the two
material-level `image` fields are the same pictures as the banner and the still).
