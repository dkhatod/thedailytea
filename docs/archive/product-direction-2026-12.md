# A paper of your own

| | |
|---|---|
| **Status** | Product direction, not a list of shipped capabilities. See the [system as built](../composition-engine.md). |
| **Audience** | Designers and contributors. |
| **Source of truth for:** | Reader goals for collecting, publishing and looking back. |

The Daily Tea is an ad-free personal garden that publishes a newspaper. The daily pleasure is opening it. The longer pleasure is discovering how one interest led to another.

A reader might follow a critic for their taste in films, then discover architecture through something that critic wrote. The paper should help the reader find that first essay years later. It should also make adding the critic a matter of seconds on a phone.

## Collect a point of view

**The reader knows the creator once. Each paper follows them on its own terms.** A reader can file the same writer under *Watching / Video essays* in one paper and *People who notice things I miss* in another. Each paper has its own subscriptions, coverage, filing, priorities and Atlas. No one needs to maintain a second, account-wide folder tree.

Today the system recognizes a source, not a person across channels. The [proposed identity model](../adr/0149-recognize-a-source-without-sharing-editorial-choices.md) would bring together the channels the reader recognizes as theirs across papers. If a filmmaker starts a podcast, connecting it to their profile helps the reader find it. Neither paper starts receiving episodes until the reader chooses that coverage for that paper.

Distinguish a published credit, a suggested match and a connection the reader makes for themselves. Show the evidence for a suggestion. Let the reader confirm, dismiss or undo a link. Two artists can inspire the same private note without ever having worked together. Correcting a mistaken link must not rewrite a published edition.

Home opens the paper. Paper Settings opens its collection. Accept a link, show what it resolves to and what future material the reader will receive, and let them correct it. Following a creator's whole output and following one column of a publication are both ordinary choices. Let people mix subjects, formats, people and private associations in their folders. A folder need not become a printed heading. Every organizational action must work without dragging and without a desktop.

## Publish what the reader asked for

Distinguish three decisions: what to follow, where to file it, and where a particular story belongs. A film critic's essay about lettering can belong in Design while the critic stays in Watching. Show the evidence for that decision and let the reader change the next one. Related coverage can share a treatment. The reader should still be able to identify the individual works.

**Essential means print every qualifying new piece.** This is a [design goal, not a current guarantee](product-architecture-2026-12.md#implementation-boundaries). Make room; vary the treatment rather than silently dropping work or promising every piece the lead. Explain the likely volume before a reader commits to a prolific source. Distinguish a failed source check from a source that published nothing.

Keep unfamiliar recommendations in a separate, clearly identified section. Say why each suggestion belongs, identify the outside source and let the reader decide whether to follow it. Discovery must not quietly change the collection or displace the reader's morning routine.

## Preserve the edition, edit the future

Once published, an edition stands, misprints included. After reading, let the reader trace a decision from a story back to the source, desk or preference that shaped it. Show the scope of a correction before applying it to future editions. Label a developing preview as provisional and a replay with different preferences as a rehearsal. Neither is the historical record.

## Keep a personal library

Saved works, clippings, notes and personal connections belong to the reader’s account. Keep their origins visible, including the paper and edition when applicable. Saving a passage does not follow its author. A reader can bring work from two papers into one Notebook entry without changing either subscription.

Make the library a place to browse in its own right. A saved quotation can help when writing about a related idea. It need not become a reminder or appear in every reading session. Let the reader choose what contributes to a portrait across papers. Following local news for practical reasons need not make it part of that portrait.

## Give each paper an Atlas

Give each paper one Atlas, with several ways in. A reader can explore from Paper Settings, open it from the paper, follow a connection from a particular work or revisit a year through a retrospective.

Make the paper's changing interests visible. Let someone follow an interest from its first appearance through new connections and later editions. Keep distinct what the reader **collected**, what the paper **published**, and what the reader **kept**. A link opened elsewhere is not evidence that someone read, watched or valued the work. A sequence of events does not prove influence. Explain connections with their supporting material.

The Atlas should be worth revisiting for pleasure. A reader should be able to recognize their own paper in a print even after the controls disappear. Let them choose what leaves the private collection and preview the actual shareable result. A retrospective should help someone rediscover a work or a turning point, not grade their curiosity.

**A test for the retrospective.** A reader remembers a blue house but not the architect. In May they clipped a photograph from a film essay. In June they started following a journal about buildings. In October they wrote about both. Let them walk back from the note to the clipping, open the exact page and take a print away. Let them decide whether the photograph started it all. The dates belong to the record; the story belongs to the reader.

## The reading nook

The workspace should feel like a familiar room at different hours. Let the art and small gestures carry the warmth. Name actions plainly and omit copy that repeats what the reader can already see. A reader who comes to file one link should see where to put it immediately. A reader who stays to explore should find an illustration, a relationship or a piece worth keeping. Reserve the most elaborate compositions for deliberate exploration and print. The collection must be comfortable at rest.

Keep the [house hand](../art-direction.md) recognizable across papers. The printed edition has its own typography rules. The application can use different navigation type and plain language. Keep controls familiar across papers without making every source look alike. Source material, personal names, imagery and the connections between works give each paper its character. The paperboy is a precedent for a small recurring character with a life beyond the controls. Art can acknowledge the hour without delaying a task or carrying information that a reader cannot get in text.

- **Light changes, furniture stays put.** Respect the existing choice of automatic, day or night appearance. Keep focus, contrast, scroll position and the reader's place when the light changes. Do not require location, recolor a photograph or alter the printed edition to set a mood.
- **Design for unfamiliar interests.** Test *People who notice things I miss* alongside a familiar desk like *Watching*. A long name, missing artwork or an unrecognized subject must still get a composed, readable treatment. An illustration library cannot define which interests are possible.
- **Design for different lives.** A first source, twelve specialist journals and a thousand mixed subscriptions each deserve a complete experience. A phone-only reader must be able to file, inspect and correct without a mouse. Never use collection size or time spent as a measure of personal growth.

## A garden worth keeping without the newspaper

A reader finds a photograph they can keep on the web, clips a detail, writes beside it and puts it on a moodboard. They never follow the site. Years later they can still use the clipping in an essay. **Web clipping comes first.** Leave room for a reader’s own photographs, documents and connected libraries without making imports a prerequisite. Notebook is a place for unfinished thoughts and finished writing, usable without Obsidian.

Automate maintenance and leave curation to the reader. Atlas might show that six saved images share a subject and let the reader explore why. It should not create a shelf or retrain tomorrow’s editor by implication. Let someone ask for a forgotten quotation or enjoy an occasional photograph from their own collection without a streak, a score or an obligation to respond.

Later, a reader might give an editor a standing brief, publish a private paper automatically or share one carefully chosen board with friends. Delegating a task is a choice, not the price of getting a good newspaper. See [reader memory and delegation](product-architecture-2026-12.md#reader-memory-and-delegation).

## What remains open

Explore the Atlas as a map of people, works and connections. Keep the geography recognizable when the reader switches from what they follow to what printed or what they kept. Selecting a line should reveal the works or choices behind it. The drawing style, workspace layout, names of controls, other priority levels, preview mechanics and formats for keepsakes remain open. Named times such as dawn and dusk are color studies, not additional preference modes. This direction does not authorize new tracking, retention, access to external content or changes to published editions.
