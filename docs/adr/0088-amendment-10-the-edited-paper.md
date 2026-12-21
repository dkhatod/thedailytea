# ADR-0088 amendment 10: the edited paper

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (the owner delegated these calls on 21 November 2026; the owner
  merges each part with the code that implements it)
- **Date:** 2026-11-21
- **Deciders:** the owner, on the agent's recommendation
- **Related:** ADR-0088, ADR-0092 (desks), design §5, §6.2, §6.3, §12.2, §14.4–14.6, §15;
  TASK-DK0446 to TASK-DK0458

## Context

The r10 draft (`harness-local/review/shots/r10-draft-resume/`, heavy and live days, A4 and
phone, 83 pages) composes real days end to end. Its geometry is mostly sound. A reader still
does not see an edited paper. The draft shows five kinds of fault:

1. **The numbers disagree.** The live cover says "Sixty minutes" and "44 min to read now".
   The contents say News is "40 briefs · 164 min" and that News holds "36 min of the
   sitting". `flow/desk_format.py` sums the full stated length of every listed brief, so a brief
   is shown at its article's length. The cover, the contents and the end page read four
   different counts. The contents number desks 1, 3, 5.
2. **Form is not judged.** An REI deals listicle leads the heavy day and pours across about
   ten A4 pages. Two 55-minute podcast transcripts print as reading features. Forced full
   mode has no length cap (`editor/modes.py`, `flow/edition_sections.py`).
3. **One story prints many times.** The live day's air-traffic story prints as about five
   separate items across News, Watching and the cover. `editor/dedup.py` collapses only
   same-source items with the same title and summary.
4. **Previews are fixed, not fitted.** `_preview_paragraphs()` takes three paragraphs,
   plus or minus one. The page kit says a preview is the paper's elastic material
   (design §5), but no slot asks a preview for a length.
5. **Desks do not rank.** The News briefing is a grid of equals. The Watching hero is a
   one-minute clip. With no stills, the watch desk falls back to a text list.

The owner also asked for two modes: a short paper that prints previews and lays them out
freely, and a long paper that prints whole articles for readers who print.

## Decision

### 1. One ledger for every number

> **Superseded by amendment 12** for the ownership of reading minutes: the editor's
> reservation is no longer the printed figure. Every frame settles its own figure from
> the words that frame printed; the one counter is `contracts.minutes.printed_words_by_item`.
> The ledger rule for counts and keys below still stands.

The editor builds one `EditionLedger` for each plan. Every count and every minute that
prints — on the cover, the contents, a desk head, a piece, the end page — reads the ledger.
Nothing else computes a printed number.

- **A printed item costs its printed minutes:** the words that the paper prints, at the
  reading speed of the style, with a floor of a quarter-minute. A brief costs about 30
  seconds, not its article's length.
- **Minutes print as typographic fractions** (owner, 23 November 2026). The ledger's
  quarter-minutes print as `¼ ½ ¾`, for example "¾ min read", "4½ min read" and "29¼ min to
  read". A whole value prints with no fraction. A plan never prints a decimal minute, and
  the critic refuses one.
- **The source's length is a separate fact.** It prints as the remainder: "12 min more".
- **The sitting binds the printed reading minutes of the front** (§2). It does not bind the
  back. Watching and listening print their stated lengths as "later", as today.
- **Room follows design §14.4,** with weights 0.5/1/2, the clamped day factor and the
  60% cap. Today's equal shares are replaced.
- **A desk head prints what it holds and what it left:** "6 stories · 9 min · 24 more in
  More, p. 11".
- **A critic rule refuses a plan whose printed numbers disagree with the ledger.** Every
  number in the plan carries a ledger key, so the rule compares keys, not strings.

*Why:* the paper's promise is a sitting of a stated length. A number that disagrees with
another number on the same page breaks trust faster than any layout fault.

**As built (22 November 2026).** The editor builds an estimate of every printed cost at
the style's base preview length, and flow settles it: `ledger.settle(printed_words)` prices
the words the paper actually printed, and those settled values are the ones the plan and
the critic read. Selection is the one place that does not settle, so a feature's room is
reserved in stated whole minutes (a preview reserves at most two) and a desk's total is
stated as `desk.<id>.pooled`. A builder formats a ledger value and the key together as a
`Keyed`, so the number reaches the primitive with its words and nobody re-parses printed
text to find it. One limit stands while no desk-weight history exists: the day factor is
1, so §14.4's weights are today's equal weights.

### 2. The front and the back

> **Clarified (#129, 20 December 2026; [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md)).** The existing desk/source order from ADR-0101 (desk edition order, then source, then stable) governs; the older story-first wording for More below does not override it, and no cross-source story/event synthesis is introduced in this PR. “More may take two pages” is not a maximum: More is unbounded and continues until exhausted. Distinguish front caps from More membership. Keep the cited relationships, every member's own identity and headline, source continuation labels and valid ALSO links; do not reopen the full-text back policy of this amendment.

An edition has a **front** and, in some modes, a **back**.

- **The front is the designed paper.** Covers, contents, desk fronts, openers, previews,
  rundown, end. Its shape does not depend on the Articles choice. The sitting binds it.
- **The back holds full texts.** It prints the full text of every reading feature in the
  front, in front order, in a plain two-column setting with no new design. Each text
  starts with its title, source and a back-reference ("from p. 4"). Each front preview
  ends with a forward reference ("continues p. 18").

The Articles choice keeps its three values, with these meanings:

| Articles | front | back |
|---|---|---|
| preview | every reading feature is a preview | none |
| auto | a feature prints in full inline when it sits well (design §6.2) **and** its best break would leave less than a third of it; otherwise a preview | only when Medium is print |
| full | every reading feature is a preview, fitted to its slot | always |

- On screen, a preview without a back ends with "12 min more · in the reader view".
- In print, a preview without a back ends with the remainder and a code to scan.
- The contents page states the back separately: "Full texts · 9 articles · 84 min ·
  pp. 17–38". A reader who prints sees the page count before printing.
- **A full text never pours through the front.** This replaces the forced-full path that
  lets one article take ten pages.

*Why:* the front can be laid out freely only if its material is elastic. Previews are
elastic; whole articles are not. The back gives readers who print every word, and the front
does not change its design for them. The newspaper "jump" and the magazine's back of book
are the precedents.

- **Owner decision, 22 November 2026** (`docs/mockups/curated-edition/back-more.html`, option
  B): **More is ordered by story, then by desk.** A story keeps its principal's headline,
  with its members beneath, each with its desk label, source and length. Items that are not
  in a story follow as one-line rows grouped by desk. The front's ALSO line ("+N more · in
  More, p. X") points to that story's heading. A source that crosses a column prints again
  as "continued". More may take two pages.

- **Owner decision, 22 November 2026: the default is Auto, read as "preview first".** A new
  reader's paper is a set of fitted previews whose titles open the reader view. A short
  article that sits well prints in full inline, because opening the reader for one more
  paragraph is not curation (the `auto` row above: its best break would leave less than a
  third). Full, with the back, is the choice for readers who print.
- **Owner decision, 22 November 2026: the back is a jump, not a reprint.** A full text
  resumes at the paragraph after the preview's cut. Its head repeats the headline small,
  with "continued from p. 4" and the source. The head's minutes are the minutes still to
  read, the same ledger number as the preview's "12 min more". A feature that printed in
  full inline has no back entry.
- **Owner decision, 22 November 2026: no separate opener for the back.** The contents page
  states "Full texts · 9 articles · 84 min · pp. 13–30" and lists each full text with its
  page. The back starts directly with its first full text, with no house prose.

### 3. Scored breaks and fitted previews

The facts builder states every **break** in a reading article's body. A break is a paragraph
boundary with its words before, its minutes after and a score. It is a fact, not an edit of
the text.

- **Never** a break inside a list, a table, code, a quotation, or after a paragraph that
  ends with a colon. Never before 60 words.
- **Prefer** a break after the second to fourth paragraph, a break before a subhead, and a
  break after a paragraph that ends a thought (a full stop, not a dash or a colon).
- **The flow asks for a length.** A slot gives a minimum and a maximum in lines. The
  flow picks the highest-scored break in that range. If no break is in range, the slot
  refuses the item with a structured reason and the arrangement search tries another
  template.

*Why:* a fitted preview is how the front fills its pages with the source's own words and
no invented text. A scored break makes the cut feel chosen, not truncated.

### 4. Stories, not items

> **Clarified by [ADR-0101 amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md).** Story grouping described here stays recorded for existing plans; #129 introduces no cross-source story or event synthesis. A story is not a second home: each member keeps one primary home per frame, and front member caps are body selection limits distinct from More membership.

Before it scores, the editor groups items from different sources into **stories**.

- **The match is conservative and lexical.** It uses distinctive title and deck tokens
  within 72 hours. No model and no new dependency. Its threshold comes from a hand-labelled
  pair set drawn from the corpus days. The match must keep **precision ≥ 0.95** on that
  set. A missed match costs a repeat; a false match hides a story, which is worse.
- **A story is scored once.** Coverage by more than one source adds a capped signal.
- **The principal item is the most printable member.** It has a reading body or a still,
  and it is in the desk where the story fits best. Each member carries
  `Reason(editor, story_member)`. Every item still appears exactly once.
- **The other members print their own headlines.** Below the principal, under a small
  `ALSO` label, each member prints on one line: its own headline (words its source
  wrote), its source and its length or kind ("NPR · video 4 min"). At most three
  members print. The rest print as one line, "+2 more · in More, p. 11", and appear in
  More with their story reason. The page does not state that the items are the same
  story. It sets them side by side, and the reader can check the match. The owner chose
  this on 22 November 2026 over a single "Also covered" line of source names, which
  claims sameness without showing evidence (design §3, anti-goals).

*Why:* grouping is the most visible thing an editor does, and "no repeats" is a story-level
promise, not an item-level one.

### 5. Form before importance

The facts builder states an item's **form**: `article`, `commerce`, `transcript`, `code`,
`notice`, `event`, `video` or `audio`. It records the evidence for the form (for example:
prices and "where to buy" headings; "Today I'm talking with" and a podcast source; the
share of the body in code blocks).

- `commerce` never leads, and never prints in full in the front.
- `transcript` goes to Listening when the paper has it, or prints as a preview with
  its listening length.
- `code` prints as a preview.
- **An ambiguous item is an `article`.** This follows the owner's rule to keep
  editorial material when the evidence is unclear.
- **The page names a form that is not an article.** A small-caps kicker above the headline
  names it: `DEALS`, `TRANSCRIPT · 48 MIN LISTEN`, `CODE`. An article carries no kicker.
  The kicker is the visible half of the form's structured reason. The owner chose this on
  22 November 2026.
- There is no setting for forms. The editor's rule (a deals post never leads, and prints
  as a brief at most) is the default. A setting is added only if the owner asks for one.

*Why:* an editor judges what a piece is before judging how important it is. A deals list
can be worth a brief. It is never the front page.

### 6. The cover follows the day; type alone is a cover

`choose_cover()` keeps choosing from the day's shape (`flow/furniture/covers.py`). The
**type cover** becomes a first-class family, not a fallback:

- One headline at display size, with the source's own deck or first sentence as the
  standfirst, and deliberate space.
- An **"Inside" plate**: the best picture elsewhere in the edition, with its desk and page.
  The cover then has a picture, and the picture points truthfully into the paper.
- At most three other stories, small.
- A cover is never only a list of equal headlines.
- **Owner decision, 22 November 2026** (`docs/mockups/curated-edition/type-cover.html`, option C
  with B's shape line): the type cover **opens the lead**. Under the nameplate is one line
  stating the day's shape from the ledger ("A 60-minute edition. 9 features, 14 briefs, 42
  more."). Then the lead's kicker, headline and credit ("15 min more · continues p. 18"),
  then the lead's opening as body text, cut at a scored break (§3), then the Inside plate.
  When the lead has no honest opening (no legal break, or a list-like body), the cover
  falls back to the Statement grammar above (option A). Every number in the shape line
  reads the ledger (§1).

A picture still changes how a story is treated, never how important it is (design §7).

### 6b. The watch list, and your shows (owner decisions, 22 November 2026)

- **Watching has its own budget.** The sitting is reading time. Watching gets its own
  guaranteed front, stated from the ledger ("To watch · 4 videos · 2 episodes · 1 h 40"),
  with a still for every piece. It never competes with reading minutes; pages, not minutes,
  limit it.
- **Your shows lead with continuity.** An episode from the reader's own list that aired
  after the last episode they watched is the strongest signal the editor has
  (`signal.continuity`, with params: show, watched, aired). Such episodes print in a
  **"Your shows" strip near the front** (on the contents spread), each with the show's
  cover art: "Black Clover · Episode 7 · you've seen 6 · aired Sat". The strongest one may
  be the cover's Inside plate. The facts come from the plugin as structured numbers, never
  from its prose.
- **Volume is not presence.** A source takes at most three places on a desk front; the
  rest go to More. "New" means new since the reader's last paper, looked back over each
  source's own cadence, so a weekly writer is not lost to a daily window.
- Evidence: `harness-local/agent-workflow/evidence/reader-walk/diagnosis.md` (on the live
  day: rss 43/71 printed, youtube 12/105, nine of them one channel, substack 0/97, anilist
  1/49).

### 6b.1 How your shows and the watch front look (owner decisions, 22 November 2026)

From `docs/mockups/curated-edition/watching.html`:
- **The Your shows strip has two grammars, and the material chooses.** When one caught-up
  episode is clearly strongest (for example, the reader is behind and the next episode is
  announced), it gets the dominant plate that breaks the foot rule, with its "Next:" line,
  and the others print as rows (option C). When no episode stands out, they print as equal
  cards (option A). The plan records which grammar it chose and why, as a structured reason.
- **The watch front is a screening room** (option A): one hero still, a 2×3 grid with the
  creator's name on every cell, and Your shows at the foot. The phone uses the same grammar.
  The hero is cropped to 2:1 around its focus so that the front fits one page; it never
  takes a second page to keep 16:9.
- **A caught-up episode may take the cover's Inside plate only when it wins the same contest**
  as every other candidate. It gets no automatic claim.
- **The source cap prints in the desk line**, for example "one of Rook Cinema's four is in
  More, p. 9". The extent line counts what the front prints.

### 6c. Text meets its contrast floor (owner decision, 22 November 2026)

- **Two golds.** A Look's accent splits by surface: the light gold stays on dark stock (the
  Paper cover is unchanged), and text on cream uses a deeper gold. For Paper it is
  `#876223` (4.77:1 on `#f2eee4`). Daylight and Quiet get their own text-safe accent
  (`docs/mockups/curated-edition/palette.html`, option A; the proposal is in
  `harness-local/agent-workflow/evidence/palette/proposal.md`).
- **Each Look's text accent on paper** (owner, 23 November 2026): Paper and Vivid `#876223`;
  Daylight `#70551a` on both grounds; Quiet `#6b6b6b`; Grid keeps `#3c5680`; the Cover Look
  takes a deep rust, `#9b5a33`, so its pink-peach accent stays on dark stock and text on cream
  is rust. Each value clears 4.5:1 on that Look's paper; the critic proves it.
- **The critic checks contrast.** `critic.text_contrast` refuses any text primitive under
  4.5:1 against its page stock, or under 3:1 at display size, so every future Look is
  checked. The muted ink the reader derives (`Page.svelte`, about 4.34:1) is stated in the
  plan so the rule can see it.

### 6d. Fair selection, ground and type (owner decisions, 22 November 2026, after the r11 reader review)

- **Rarity starts now.** The editor measures each source's cadence from the publication dates
  of the items already in its pool. When the paper's memory (ADR-0096) exists, the memory
  refines this value. A weekly essayist then beats a wire that posts twelve times a day, and the
  reason states the cadence.
- **Selection does not forget.** Variety penalties carry across the pooled desk loop. A
  penalty does not clamp a weight to zero and turn the choice into a tie. Among equal reading
  candidates, the more substantial piece wins; the shortest piece does not.
- **A Short is not a hero.** The YouTube plugin already marks `is_short`. The editor never gives
  a Short the cover or a desk front's hero plate, and Shorts print at their own size.
- **Shorts print as a vertical strip on Watching**: up to four tall thumbnails under the grid,
  with a count and the minutes. Later, a setting on each YouTube source ("Include Shorts",
  default on) will remove them for a reader who wants only full-length video. It is deferred
  and not part of this amendment's build.
- **A long piece can lead.** The lead is the strongest story whatever its length. When it is
  longer than the sitting, the cover and the opener print its preview up to an honest break
  (DK0453) and jump to the back. Length does not decide the lead; commerce cannot lead (§5).
- **The masthead states what the paper holds**, for example "Six minutes for Dhruv", and it
  agrees with the contents and the ledger. The budget is a setting, not a headline.
  Owner, 23 November 2026: the line is spelled out and states reading time only, rounded to
  the whole minute ("Thirty minutes for Dhruv"); watch and listen time stay in the contents.
  An item that costs under a quarter-minute prints no length at all.
- **Fill the sitting, then stop** (owner, 23 November 2026): the editor prints up to the
  sitting, but only with pieces that earn their place. A thin day prints a shorter paper and
  says so; the paper is never padded to reach the number.
- **Watching is a showcase, budgeted by room, not minutes** (owner, 23 November 2026): a video
  communicates through its still and its title, so choosing among videos is cheap and a tile
  takes little room. Video minutes do not count against the sitting. The watch desk is limited
  by the room it takes (tiles on its front and pages), and its contents line states a count
  ("12 to watch"), not a minute total; each tile still prints its own length.
- **A repeated picture is the author's section break** (owner, 23 November 2026): every copy of
  a picture repeated in one article is removed, and its position becomes a section break that
  previews prefer as a cut. The paper prints it as a centred asterism (⁂) in the Look's accent.
  A picture that repeats across three or more of one source's posts is that source's furniture
  and is removed everywhere, with its reason recorded.
- **Watching takes one spread on a normal day** (owner, 23 November 2026): its front and one
  facing page, about 8 to 12 tiles and a hero; further videos are counted in More.
- **A desk front ranks** (owner, 23 November 2026; §7 brought forward): one hero with its picture
  and preview, then a ranked list of headlines with source and length that fills the page. A
  front never leaves most of its page empty.
- **A section the reader adds is made of sources they pick** (owner, 23 November 2026): a
  name plus a set of sources; how it prints follows those sources' forms (DK0460). Keyword or
  topic sections are not part of this amendment.
- **Every followed source that lost is named in More** by its real name and voice, for example
  "Astral Codex Ten · 2 essays this week · 7–8 min". Every source that is silent for weeks is
  listed on one closing line, "Quiet: …", with none left out. No source gets a quota on a front.
- **Every Look has two grounds.** Fronts (stock) and inside pages (paper) differ in every Look.
  Daylight gets a light sand stock that is distinct from its alabaster paper, and the critic
  refuses `stock == paper`.
- **Code has a typeface.** One self-hosted, open-licence monospace cut sets inline and block
  code. It is inline at about 0.88em on a faint tint and never split out of its sentence.
- **Desk colour signatures, option B** (owner, 23 November 2026,
  `docs/mockups/curated-edition/desk-signatures.html`): each desk's head rule, its name, its
  folio and its contents-page marker take the desk's colour. The colours are News gold, Local
  brick, Watching indigo, Listening teal and Long reads plum; More stays ink. Each value is
  solved per Look and ground to the smallest step that clears 4.5:1. The machine-readable
  table is in the page (`desk-signatures-tokens`). Watching keeps the Look's ground (option C was
  not chosen).
- **Daylight's grounds:** sand stock `#e6d8b6` for fronts and alabaster paper `#f9f6ef`.
- **Rules carry tone:** head rules are drawn in ink or the desk colour, and dividers are soft
  hairlines.

### 6d.1 A fetched page is not a story (owner decision, 23 November 2026)

- A stored item whose body is a fetched web page carries the publisher's menus, rails and footer
  as prose. The facts builder removes the page's frame and records one structured reason on
  `ItemFacts.unrecoverable`: `{kind: "facts", code: "body.unrecoverable", params: {kept_words,
  removed_blocks}}`. The `facts` kind extends the `Reason` literal; the contract's
  `SCHEMA_VERSION` does not move, as in amendment 11's `art` kind.
- When cleaning left fewer than forty words and more words than survived were removed, the
  item is a **short entry**: its headline, a reader-facing source name, the surviving sentence
  and a `Read it at <source>` pointer. A bare domain or the owner's feed slug is not a reader-
  facing name, so no pointer prints without one. The editor reads the recorded reason to choose
  the notice; no reading minutes are claimed. The item is never dropped and never given a full
  page. The floor and the pointer live in one facts rule, so dropping such items later is one
  line at its caller.

### 6e. Reader memory, bold moves and the colophon (owner decisions, 23 November 2026)

- **The paper remembers what the reader read.** It records, per user, which pieces the reader
  opened and finished. Tomorrow's paper does not reprint a finished piece. It follows a story
  or series the reader read ("part 9; you read part 8"). A piece the reader **skipped on
  purpose** (dismissed, or passed in the reader view without opening) is not offered again in
  the same form. Every effect of memory prints its structured reason. No hidden learned
  weights adjust a source's space.
- **What the memory counts** (owner, 23 November 2026). This widens ADR-0096, which counted
  only an open: the reader view also records a **finish** when the reader reaches 90% of the
  piece, and "Forget what I opened" clears finishes too. A **dismiss** retires the piece. A
  piece whose page the reader **saw but did not open** is not judged on one pass, because the
  reader may only have lacked time: it may be offered once more, in a later edition, and a
  second pass unopened retires it. Opening and leaving within about ten seconds counts as a
  pass. A piece never shown to the reader is not a pass. Every retirement prints its reason
  (`reader_dismissed`, `reader_passed_twice`) where the reader can inspect it.
- **One print switch** turns all four bold moves off for print.
- **The reader view records how far the reader read** (owner, 23 November 2026): the deepest
  point reached in a piece, as a share of its length, per user. A finish is that share at 90% or
  more. The depth serves the finish rule and the outcome evaluation; it never becomes a hidden
  weight, the reader can see it, and "Forget what I opened" clears it.
- **The paper may make four bold moves when the day earns them**: a **poster cover** (one
  story clearly leads and has a strong picture: full bleed, headline set very large); a
  **day accent** (taken from the lead picture's palette, held to the contrast floor of §6c;
  the Look still sets type and grounds); a **breathing page** (one picture or pull-quote given
  a page between dense sections); a **quote spread** (an essay that earns it opens with a
  large pull-quote). Each move is decided once per edition and recorded with its reason.
- **Print can refuse them.** Bold moves are made for the screen. A reader who prints can turn
  them off (ink-heavy poster covers and breathing pages are the first to go); the printed
  paper keeps its page count honest after the choice.
- **The front ends with a colophon.** A quiet last page: today's sources, the reading time,
  and one "Tomorrow" line drawn from memory (for example, the next part of a series that is
  due). It closes the edition as a magazine's colophon does.

### 7. Desk fronts rank

- **The briefing front** prints a lead, a second and briefs, then one line for what it
  left: "24 more in More, p. 11".
- **The Watching front** is a screening room. Its hero is the video with the highest
  watch value that has a still. A clip under three minutes is not the hero unless it is
  a favourite. A video with no still prints as a row.
- **The Long reads front** prints one opener and fitted previews.

### 8. Furniture tells the truth

- The folio prints the section's name. The preset's name prints once, on the cover.
- A source prints as its publisher's name, never as a feed slug ("theverge", "hnrss",
  "feeds"). The name comes from the first of these that exists:
  1. the reader's alias for the source;
  2. a name the source states (feed title, channel name);
  3. the literal domain of the item's address (`theverge.com`);
  4. none, in which case no source line prints.

  The paper never prettifies a domain into a name, because that guesses words nobody
  stated. The facts record which rule applied (`source_name_kind`). The owner chose this
  order on 22 November 2026. The alias is a per-source setting that a later task adds.
- **A source has one name everywhere.** The same order names a source in the paper, the
  Library and the reader. The alias is account-wide, not per paper. It is edited in the
  settings-v5 source panel: the panel's title is the name, a line under it says where the
  name came from ("From the feed's title", "Your name · feed says …"), and Reset returns
  to the stated name. The owner chose this on 22 November 2026.
- The contents number only the desks that print.
- Counts agree in number ("1 feature").

## Consequences

- The plan's contract gains the ledger keys, item form, breaks, stories and the back.
  The schema version rises (ADR-0088 rule) in the tasks that change the shape.
- The bar's contested-spread count stays as a secondary measure. The primary judge is
  the **editor's read** (TASK-DK0447): mechanical truth checks over every corpus day,
  plus a rubric read by an independent reviewer and the owner.
- `flow/edition_sections.py` (983 lines), `facts/body.py` (975) and `flow/block_parts.py` (795) are
  past the ceiling. They split before this work extends them (TASK-DK0448).
- The phone keeps its own design track (plan steps 7–8). This amendment does not design
  the phone.

## Rejected

- **Full articles inline in full mode.** Rejected: one long article takes over the front,
  and the page count cannot be predicted.
- **Model-based story clustering.** Rejected for now: it adds a dependency, and the
  conservative lexical match has not yet been shown to fall short.
- **Picture leads only.** Rejected: it would let a picture make a story important.
