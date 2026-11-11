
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
| `item-08` "The pier that was built for a trade that stopped" | a second long read: a plate, a deck, 15 paragraphs | the day near the ceiling: on the phone this story is **held for length** and reaches the reader as a **door** on the close page |

**Why it exists, in one sentence:** a rule that does not fire can be traced to the item that should
have caused it — a banner against a plate, a no-deck item, a note line, a directory, a partial
source.

Build: `PYTHONPATH=backend uv run --project backend python scripts/slice/build.py mixed-day`.
It prints the accounting with no missing blocks. Measured 2026-11-11, with `item-08` added:
**A4 13 pages** (12 with regions, 1 close), all **9 items printed, 0 held**, 51 of 54 blocks printed.
**Phone 14 pages**, 8 printed, **1 held** — `item-08` (`held.needs-block`, "does not fit whole in the
pages the edition has left") — and it reaches the reader as **one door** on the close page, with its
own title, deck and URL. That is the fixture's other job: the doors and the briefs exist only when a
day is near the ceiling, and a phone edition of this material is.

A4 still has room: 13 of the 16-page budget, so a hold there needs roughly four more pages of
material (a third long read, or two more short items). The budget is **not** shortened to force it.
