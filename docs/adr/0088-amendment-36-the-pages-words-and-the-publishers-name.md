# ADR-0088 amendment 36 — the page's words, the publisher's name, the picture's words

| | |
|---|---|
| **Status** | Proposed (drafted with the code; a human accepts it) |
| **Date** | 1 December 2026 |
| **Amends** | ADR-0088 (the curated engine), ADR-0095 (a source has one name), ADR-0010 (the block set) |
| **Owns** | The facts that decide what words a body prints (`facts.chrome_cut`, `facts.body_pictures`, `facts.pictures.lead_picture`) and what name a byline prints (`facts.source_names`) |

## The finding (the News study, 1 December 2026)

`evidence/news-study/study/RULING-NEWS.md`, four leaks on every page of every paper:

1. **body chrome printed as prose** — "Posts from this author will be added to your daily email
   digest and your homepage feed.", "Verge subscribers, don't forget…", "Skip to content … Sections
   Forum". A fetched page writes one `<div>` per paragraph, and the SDK welded them into one block
   with no space ("…public trust.Posts from this author…homepage feed.Thirty minutes…"), so the
   whole-paragraph rule dropped the writer's sentences with the page's.
2. **a caption printed twice** — "…hands-free mode. Credit: Jonathan Gitlin" under the picture and
   again as a body paragraph.
3. **raw source ids as bylines** — `hnrss`, `feeds`, `theverge`.
4. **the lead picture stated no caption and no credit** (GAP 10).

## The decision

**1. A paragraph is cut, not dropped, while a sentence remains.** `facts.chrome_cut.excise_chrome`
cuts (a) an edge run of two to sixteen words that is the page's control vocabulary
(`body_chrome.control_run`), (b) a whole sentence that is the page's stock phrase or a rights line
(`body_chrome.page_sentence`), and (c) the second copy of a sentence the page printed twice. It
refuses when nothing but furniture would remain — that block keeps the whole-block rule — and when
the paragraph is a plug or a rights line, so those keep their existing reason. The words cut are
recorded with the body's existing `chrome` edit. The SDK flushes at a block-level element (`div`,
`section`, `article`, `aside`, `header`, `footer`, `main`), so a page's controls are never welded to
a writer's sentence in the first place (ADR-0010 amendment, block set unchanged).

**2. A picture's words print beside the picture, once.** A figure's caption is harvested (C1) onto
the picture; a paragraph that repeats it goes (`facts.body_pictures.without_caption_copies`). A
stored body that predates the harvest sets the caption's words twice in one paragraph: the second
copy goes and the first becomes the picture's own caption (`facts.body_pictures.bound_captions`).
A body that prints the same run of eight words twice is never rescued into the paper by a cut.

**3. The lead states what the page states.** The lead picture carries `caption`, `credit` and
`credit_label` (`contracts.blocks.Picture`, additive). They come from the figure under the
headline, which the SDK keeps as the card's `caption`; `facts.body_pictures.lead_words` splits the
credit with the one label table. An `alt` is never a caption and never a credit.

**4. A byline names a publisher, never plumbing** (amends ADR-0095). The order stays: the source's
stated name, the item's stated name, a plugin that is its own publisher, the address. Two readings
sit inside it:

- a stated name that names no part of the link's own address is the **feed's** name, not the
  story's: Hacker News states "Hacker News: Front Page" on Wired's story, and an aggregator is a
  via, never a byline (`facts.source_names.states_host`);
- an address the day names once is named for **all** its items: an item that states "The Verge" for
  theverge.com names it for the day's other theverge.com items, so one publisher cannot print two
  names on one page (`facts.source_names.names_by_host`, passed as `build_facts(named_hosts=…)`).

The owner's stored label ("hnrss", "feeds") never prints: that was already ADR-0095 and it holds.

## What this does not decide

- Which shape prints a caption, and where (`page-shapes`, the news study's B2).
- Whether the paper ever prints an aggregator as a *via* line. Today it prints the publication's
  name and no via: there is no via slot in the edition's vocabulary.
- Deduplication of one photograph across two URL shapes (`photo_key`, out of scope here).

## The falsifiers

`backend/tests/test_facts_chrome_blocks.py`, `test_facts_source_names.py`, `test_picture_essay.py`,
`test_curated_facts.py`; the corpus probes in
`harness-local/agent-workflow/evidence/picture-sourcing/` (`probe_fx1.py`, `bylines_fx1.py`,
`chrome_sample_fx1.py`), measured on `live-2026-11-28`, `live-2026-11-16`, `fullstory-2026-11-16`
and the re-read day `corpus/nightly/live-2026-11-28-harvest.json`.
