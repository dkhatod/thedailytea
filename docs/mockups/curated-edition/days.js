// Five days for the curated-edition specimen book (TASK-DK0363, lane B).
// Every creator, title, source and sentence here is INVENTED. No picture exists: `art`
// describes a placeholder the page draws (kind, aspect, palette, label), or is null.
// days.html loads this file with <script src> and prints its text unchanged.
//
// What the checker would need to read from this file to test it is declared at the end,
// in window.CHECK_EXPECT.
window.DAYS = {
  paper: { name: "The Daily Tea", date: "Friday 13 November 2026", reader: "Dhruv" },

  // A favourite belongs to a creator, not to an item.
  favourites: ["Iris Okafor", "Tamarind Studio", "Second Window"],

  // The selector's reasons, in the shape material.js uses. Every value below is true of
  // the item it is attached to.
  reasonText: {
    favourite: { says: "You marked {who} as a favourite.", control: "Favourites" },
    continuity: { says: "The next part of {series}, which you follow. The paper printed part {prev} on {prevDate}.", control: "Favourites" },
    rarity: { says: "{who} publishes about {every}. This is new.", control: "Lean" },
    freshness: { says: "Published {when}.", control: "Lean" },
    fit: { says: "It takes {minutes} minutes, and this sitting has room.", control: "Time" },
    preview: { says: "{minutes} minutes of unbroken text. This sitting prints the opening.", control: "Articles" },
  },

  days: {
    /* =====================================================================
       DAY 1 · A READING DAY
       seven items: three long articles, three short ones, one video.
       ===================================================================== */
    reading: {
      label: "Reading day",
      statement: "Forty-two minutes to read. Five features. Two more besides.",
      lead: "r1",
      extent: { read: 42, watch: 21, listen: 0 },
      features: [
        { id: "r1", mode: "full", reasons: [["favourite", { who: "Iris Okafor" }], ["rarity", { who: "The Long Shore", every: "every three weeks" }]] },
        { id: "r2", mode: "full", reasons: [["fit", { minutes: 12 }], ["freshness", { when: "this morning" }]] },
        { id: "r3", mode: "full", reasons: [["freshness", { when: "yesterday" }]] },
        { id: "r4", mode: "preview", reasons: [["fit", { minutes: 3 }]] },
        { id: "r5", mode: "full", reasons: [["freshness", { when: "this morning" }]] },
      ],
      groups: [
        { id: "read", label: "To read", items: ["r1", "r2", "r3", "r4", "r5", "r6"] },
        { id: "watch", label: "To watch", items: ["r7"] },
        { id: "listen", label: "To listen", items: [] },
        { id: "ahead", label: "Coming up", items: [] },
      ],
      // The running order. `t` is the template of page kit §7.1.
      pages: [
        { t: "cover, picture", lead: "r1" },
        { t: "contents" },
        { t: "opener, wide", id: "r1", blocks: [0, 1], stock: true, air: true, lead: "r1", features: ["r1"] },
        { t: "continuation", id: "r1", blocks: [2, 10], features: ["r1"] },
        { t: "continuation", id: "r1", blocks: [11, 15], from: 4, features: ["r1"], finding: "the last page of a body prints short: §8's ladder has no move for the blocks that remain, and §5 forbids printing anything else after the text" },
        { t: "opener, type", id: "r2", blocks: [0, 3], features: ["r2"] },
        { t: "continuation", id: "r2", blocks: [4, 12], features: ["r2"] },
        { t: "opener, side", id: "r3", blocks: [0, 4], split: 3, features: ["r3"] },
        { t: "continuation", id: "r3", blocks: [5, 13], features: ["r3"] },
        { t: "read pair", a: "r4", b: "r5", blocks: [0, 1], features: ["r4", "r5"] },
        { t: "back, short", groups: ["read", "watch"], end: true },
      ],
      items: {
        r1: {
          kind: "article", title: "The tide mill that grinds on the ebb", creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "It has no engine, no dam and no staff. It still turns out flour for four bakeries, for two hours a day.",
          minutes: 16,
          art: { kind: "photograph", aspect: "3:2", palette: ["#2f3330", "#a8b2a6", "#eee9dc"], label: "the wheel at slack water" },
          body: [
            { p: "At the top of the tide the wheel turns backward for an hour, and nobody at the mill tries to stop it. The stones lift, the water does what water does, and the miller walks down to the sill with a mug and waits for the ebb." },
            { p: "The building is four hundred years old and has been repaired so often that its oldest part is the ironwork. Two sets of stones, one sack hoist, a wall of elm boards that swells shut in wet weather and has to be pushed. There is no engine anywhere in it, and no electricity beyond one cable that runs a lamp." },
            { p: "It works two hours in twenty-four, and those two hours grind about three hundredweight of flour. That is enough for four bakeries and a farm shop, which is the whole of the business." },
            { quote: "People ask how I make it pay. It pays because it is small. If I doubled it I would need a second man, and then I would need to sell twice as much, and then I would need to grind three tides a day and I would be buying grain instead of growing it.", by: "Alice Fenwick, the miller" },
            { h: "Why the ebb and not the flood" },
            { p: "A tide mill can be built to work on either flow. This one works on the ebb because the pond behind the wall fills over six hours and empties in four, and a wheel wants a steady head rather than a large one." },
            { p: "The gear is oak, with apple for the teeth, because apple wears smooth instead of splintering. Fenwick replaces about a dozen teeth a year, on a bench by the door, in the weeks when the tides are poor and there is nothing to grind." },
            { p: "The wall itself is the expensive part. It is a scheduled monument, which means that when a stone moves nobody may simply put it back. A survey in March cost more than the year's flour sales." },
            { h: "The two hours" },
            { p: "Work starts when the water has fallen far enough to clear the wheel, which on a spring tide is about an hour and a half after high water. The sluice gate is a rack and pinion that takes two hands and most of a person's weight." },
            { p: "Then it is filling, watching, knocking the hopper, and sweeping. The stones have to be fed evenly or they heat, and a heated stone scorches the meal, which cannot be sold. Fenwick judges the feed by ear from the far end of the room, and stops the whole thing if the note changes." },
            { quote: "The grain comes from two fields I can see from the door. There is no part of this that I cannot walk to in ten minutes, and that is the whole of the design.", by: "Alice Fenwick" },
            { p: "The flour is stoneground and wholemeal and tastes of the wheat it came from, which changes in June when the new crop comes in. Two of the bakeries have stopped buying it at least once, for the ordinary reason that a mill with no engine can also have a week with no wind to dry the grain." },
            { p: "Fenwick took the mill over from her uncle in 2011, when the last commercial miller on this coast retired. She had been a marine surveyor. She says the two jobs are the same job: you look at a thing that is mostly underwater and you decide what is holding it up." },
            { p: "The wheel was rebuilt in 2018 by a firm from the other side of the country, and it has not been touched since. The next big job is the wall, and there is no money for the wall, and there is no plan for the wall that does not involve a grant. Meanwhile the tide comes twice a day and the stones turn for two hours, and the flour goes out on a bicycle." },
          ],
        },
        r2: {
          kind: "article", title: "Seven winters of measuring one tree", creator: "Bram Holt", outlet: "Outpost",
          deck: null, minutes: 12,
          art: null,
          body: [
            { p: "The tree is a sessile oak on the parish boundary, and I have measured it every January since 2019, with a tape, at the same height above the ground, in the same week of the month. This is the record, and what I think it shows." },
            { p: "The first measurement was 212 centimetres. The seventh was 224. If you divide that by seven you get a tidy number and a false one, because the growth did not happen evenly and two of the seven winters were not winters." },
            { quote: "A record kept badly for seven years is worth more than a record designed well and kept for seven months.", by: "Ellen Marsh, who taught me the tape method" },
            { p: "Winter one: 212. I was measuring at chest height because that was convenient, and I have kept to it, which means the number describes a tree at a height that was chosen by my own arm." },
            { p: "Winter two: 215. The tape had stretched. I bought a steel one and started again, and the two records do not join, so the series now has a seam in it that I cannot remove." },
            { p: "Winter three: 217. This is the year a neighbouring ash came down and the oak got light on its western side for the first time in decades. The ring of growth at the base, which a friend read for me, is wide on that side." },
            { p: "Winter four: 219. Nothing happened. It was a cold spring and a dry June and the tree did what trees do in a bad year, which is almost nothing, invisibly, at a scale of time I cannot see." },
            { p: "Winter five: 220. I began measuring the ground as well, because a tape around a trunk says nothing about what the roots are doing, and I had started to suspect that the interesting part of the tree is the part I cannot measure." },
            { p: "Winter six: 222. Two centimetres. I checked it four times on the day, and then again in February, and it stayed two centimetres, so it is in the record as two." },
            { p: "Winter seven: 224. The tree is now taller than the tape. I have started using a ladder, which means the height has changed and the record has another seam." },
            { p: "What the seven numbers show, I think, is mostly me: a man who moved the height, changed the tape, skipped a February, and got better at standing still. The tree grew a little in the middle of all that." },
            { p: "Next January I will do it again, and I will write down the weather first, because the weather is the only part of this that I can still be wrong about on the day." },
            { p: "Winter eight is not due for another two months and I am already thinking about it, which is the part of a long record that nobody warns you about: it stops being about the tree and starts being about the keeping." },
            { p: "The tape hangs on a nail by the door. The notebook has a coffee ring on the cover and the first page has a height on it that I now know was wrong by three centimetres, and I have left it in, because a record with its mistakes in it is the only kind that can be trusted." },

          ],
        },
        r3: {
          kind: "article", title: "The recipe book the harbour bakery lost twice", creator: "Neve Sandberg", outlet: "The Long Shore",
          deck: "A ledger of forty-one loaves, written by three hands, found in a box of tide tables.",
          minutes: 9,
          art: { kind: "photograph", aspect: "2:3", palette: ["#4a4136", "#c9b48d", "#f3ecdd"], label: "the ledger, open", },
          body: [
            { p: "The book is a hardbacked accounts ledger, the sort a shop would have kept its debts in, and the first eleven pages are a fortnight of somebody else's groceries. The recipes start on page twelve, in pencil, in a hand that presses hard." },
            { p: "It came to the museum in a box of tide tables, which is where it had been for thirty years, because the person who donated the box was told it was a box of tide tables." },
            { p: "There are forty-one recipes, and the ones worth reading are not the bread. They are the notes in the margin: 'too salt when the wind is east', 'this one rises while the kettle boils, so do it first'." },
            { quote: "The book is not a recipe book. It is a record of a kitchen arguing with the weather for sixty years.", by: "Ida Petrie, the museum's archivist" },
            { h: "Three hands" },
            { p: "The first hand writes to 1948 and uses ounces. The second starts in 1951, uses pounds, and crosses out most of the first hand's sugar. The third is a child's, and appears only in the margins, and asks questions that nobody answered." },
            { p: "The bakery closed in 1994. The oven was taken out in 1996 and is now a bench outside a garden centre on the coast road, which is where the second half of this story went." },
            { p: "Petrie has been transcribing the book for two years, at the rate of about four pages a month, because the pencil is soft and the paper is foxed and the whole thing has to be photographed before it is touched." },
            { quote: "Every transcription is a translation. I have written 'fold' where she wrote a word that is not fold, and I will put a note in the margin saying so.", by: "Ida Petrie" },
            { p: "The book will be on display for six weeks from Saturday, open at the page with the saffron buns, under a case that keeps the light off it. After that it goes back into the dark, which is the only thing that has ever preserved it." },
            { p: "The museum has also put the forty-one recipes online, all of them, including the four that nobody can read. It seemed wrong to choose." },
            { p: "The oven that came out in 1996 is the reason the recipes read the way they do. It was a brick oven with no thermostat, so every temperature in the book is a description: a hand held in the mouth for a count, a loaf that sounds hollow, a tray that browns in the time it takes to walk to the harbour and back." },
            { p: "That is why the modern bakers who have tried the book cannot reproduce it. The instructions are not incomplete. They are complete about a building that no longer exists." },
            { p: "The last page has a list of names and a date, 1961, and no explanation. Petrie thinks it is a rota. It is forty-one names, one for each recipe, which is either a coincidence or the tidiest thing in the whole book." },

          ],
        },
        r4: {
          kind: "article", title: "The bus that waits for the 6:40", creator: "Kite & Comb", outlet: "Kite & Comb",
          deck: "A timetable change of two minutes that has taken four years to agree.",
          minutes: 3,
          art: { kind: "photograph", aspect: "16:9", palette: ["#28323f", "#8fa3b5", "#f0efe9"], label: "the stand at the station" },
          body: [
            { p: "From Monday the 17A will hold at the station for two minutes longer, so that the 6:40 arrival has time to reach it. The change was requested in 2022 by the parish council and refused twice on the grounds that it would make the service late." },
            { p: "It will make the service late, by about ninety seconds, for the six passengers who stay on past the hospital." },
            { p: "The operator has agreed to try it for twelve weeks and to count what happens." },
            { p: "The two minutes are not new time. They were already in the timetable at the depot, where the bus sat with its doors open and nobody on it." },
          ],
        },
        r5: {
          kind: "article", title: "A correction, and an apology", creator: "Outpost", outlet: "Outpost",
          deck: null, minutes: 2,
          art: null,
          body: [
            { p: "Last Friday we printed that the harbour wall had been closed for repair. It has not been closed. It was closed for one afternoon in October, for a survey, and the notice we read was the October one." },
            { p: "The error was ours and not the harbour board's, and it was in a paragraph that also contained the word urgent, which made it worse." },
            { p: "We have corrected the online copy. The printed copy is what it is, and this is the correction." },
          ],
        },
        r6: {
          kind: "article", title: "What the harbour wall is actually made of", creator: "Halvard Rue", outlet: "The Long Shore",
          deck: "Not stone all the way down. A core sample answers a question the town has argued about since 1974.",
          minutes: 5,
          art: { kind: "photograph", aspect: "1:1", palette: ["#3b3a35", "#b3b0a4", "#efece2"], label: "a core sample on a bench" },
          body: [
            { p: "The core is eleven centimetres across and 2.4 metres long, and it sits on a trestle in the harbour office where anyone can look at it. The town has been arguing about the wall since 1974, when a lorry went through the top course and the repair was done in a hurry." },
            { p: "The top 40 centimetres are granite, set in a hard grey mortar. Below that is a rubble core of beach stone and lime, and below that, at 1.9 metres, is a layer of compacted clay that nobody expected." },
            { p: "The clay is why the wall leaks in one place and not another, and why the 2019 grouting programme worked at the north end and did nothing at all at the south." },
            { p: "The survey was paid for by the yacht club, which wanted to know whether its moorings were sheltered by a wall or by a rumour." },
            { p: "They are sheltered by a wall. The report says the wall is sound and will need attention in about fifteen years, which is the answer that costs the least and satisfies nobody." },
            { p: "The core sample is to go to the school in the spring, where it will be the single heaviest object in the science cupboard." },
          ],
        },
        r7: {
          kind: "video", title: "Rebuilding a herring boat by eye", creator: "Second Window", minutes: 21, favourite: true, when: "Yesterday",
          art: { kind: "video still", aspect: "16:9", palette: ["#2c3b3e", "#97b6b2", "#eef2ee"], label: "the hull, right way up" },
        },
      },
    },
    /* =====================================================================
       DAY 2 · A WATCHING DAY
       four episodes of three series, eight videos from five creators, one article.
       ===================================================================== */
    watching: {
      label: "Watching day",
      statement: "One hundred and eighty minutes to watch. Ten features. Three more besides.",
      lead: "e1",
      extent: { read: 8, watch: 180, listen: 0 },
      features: [
        { id: "e1", mode: "notice", reasons: [["favourite", { who: "Tamarind Studio" }], ["continuity", { series: "Tidewater", prev: 4, prevDate: "Friday 6 November" }]] },
        { id: "e3", mode: "notice", reasons: [["rarity", { who: "Kettle & Rye Studio", every: "twice a year" }]] },
        { id: "v1", mode: "notice", reasons: [["favourite", { who: "Second Window" }]] },
        { id: "v2", mode: "notice", reasons: [["favourite", { who: "Second Window" }], ["freshness", { when: "yesterday" }]] },
        { id: "e2", mode: "notice", reasons: [["continuity", { series: "Tidewater", prev: 5, prevDate: "Friday 13 November" }]] },
        { id: "e4", mode: "notice", reasons: [["freshness", { when: "out today" }]] },
        { id: "v4", mode: "notice", reasons: [["freshness", { when: "out today" }]] },
        { id: "v5", mode: "notice", reasons: [["freshness", { when: "out today" }]] },
        { id: "v6", mode: "notice", reasons: [["freshness", { when: "out today" }]] },
        { id: "a1", mode: "preview", reasons: [["favourite", { who: "Iris Okafor" }], ["preview", { minutes: 8 }]] },
      ],
      groups: [
        { id: "read", label: "To read", items: ["a1"] },
        { id: "watch", label: "To watch", items: ["e1", "e2", "e3", "e4", "v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8"] },
        { id: "listen", label: "To listen", items: [] },
        { id: "ahead", label: "Coming up", items: [] },
      ],
      pages: [
        { t: "cover, portrait", lead: "e1" },
        { t: "contents" },
        { t: "watch bands", a: ["e3", "e4", "e2"], head: "Two series, both out today", features: ["e3", "e4", "e2"] },
        { t: "watch bands", a: ["v1", "v2"], head: "Two from Second Window", features: ["v1", "v2"], pair: [["v8", "Also from Second Window"]] },
        { t: "watch lead", id: "v4", band: ["v5", "v6"], features: ["v4", "v5", "v6"] },
        { t: "opener, wide", id: "a1", blocks: [0, 2], preview: true, features: ["a1"] },
        { t: "back, short", groups: ["watch"], end: true },
      ],
      items: {
        e1: {
          kind: "episode", title: "The Tuesday Boat", series: "Tidewater", episode: 5, of: 8,
          creator: "Tamarind Studio", minutes: 31, favourite: true, when: "Out today",
          art: { kind: "key art", aspect: "2:3", palette: ["#1c2a30", "#d9793f", "#f4e3c8"], label: "Tidewater" },
        },
        e2: {
          kind: "episode", title: "Slack Water", series: "Tidewater", episode: 6, of: 8,
          creator: "Tamarind Studio", minutes: 29, favourite: true, when: "Out today",
          art: { kind: "key art", aspect: "2:3", palette: ["#22303a", "#4f9ea8", "#eaf1ee"], label: "Tidewater" },
        },
        e3: {
          kind: "episode", title: "Salt, Fat, Patience", series: "The Long Kitchen", episode: 2, of: 6,
          creator: "Kettle & Rye Studio", minutes: 26, when: "Out today",
          art: { kind: "key art", aspect: "2:3", palette: ["#3a2418", "#c07a3c", "#f6e8d4"], label: "The Long Kitchen" },
        },
        e4: {
          kind: "episode", title: "Last Stop, Anyone", series: "Night Bus", episode: 1, of: 4,
          creator: "Fen & Field", minutes: 24, when: "Out today",
          art: { kind: "key art", aspect: "2:3", palette: ["#151821", "#7b6fd0", "#e9e6f5"], label: "Night Bus" },
        },
        v1: {
          kind: "video", title: "One plank, one chair, three hours", creator: "Second Window", minutes: 18, favourite: true, when: "Out today",
          art: { kind: "video still", aspect: "16:9", palette: ["#3a2c20", "#c08c56", "#f2e6d6"], label: "a chair, half made" },
        },
        v2: {
          kind: "video", title: "How a rope walker lays a hundred fathoms", creator: "Second Window", minutes: 12, favourite: true, when: "Yesterday",
          art: { kind: "video still", aspect: "16:9", palette: ["#2f3628", "#a8b480", "#f0f1e4"], label: "the rope walk" },
        },
        v3: {
          kind: "video", title: "I fixed the door for a year", creator: "Bench Dog", minutes: 9, when: "Wednesday",
          art: { kind: "video still", aspect: "16:9", palette: ["#332c26", "#b08858", "#efe8dd"], label: "a workshop door" },
        },
        v4: {
          kind: "video", title: "Walking the whole sea wall at low water", creator: "The Slow Mile", minutes: 22, when: "Out today",
          art: { kind: "video still", aspect: "16:9", palette: ["#26333a", "#9cb4b8", "#eef1ef"], label: "the sea wall" },
        },
        v5: {
          kind: "video", title: "A kettle, a whistle and a bad idea", creator: "Quiet Signal", minutes: 7, when: "Out today",
          art: { kind: "video still", aspect: "16:9", palette: ["#2b2b33", "#8f8fa8", "#eeeef4"], label: "a kettle on a bench" },
        },
        v6: {
          kind: "video", title: "Wiring a lamp for the shed", creator: "Quiet Signal", minutes: 11, when: "Out today",
          art: null,
        },
        v7: {
          kind: "video", title: "Twenty knives, one sharpening stone", creator: "Nine Volt Kitchen", minutes: 34, when: "Yesterday",
          art: { kind: "video still", aspect: "16:9", palette: ["#26262a", "#b9b2a4", "#f1efe8"], label: "twenty knives" },
        },
        v8: {
          kind: "video", title: "Three joints without a screw", creator: "Second Window", minutes: 15, favourite: true, when: "Monday",
          art: { kind: "video still", aspect: "16:9", palette: ["#3a2c20", "#c08c56", "#f2e6d6"], label: "a dovetail" },
        },
        a1: {
          kind: "article", title: "The season of the six o'clock ferry", creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "What a small boat does for a town when the last train has already gone.",
          minutes: 8,
          art: { kind: "photograph", aspect: "16:9", palette: ["#20303c", "#8ba8b8", "#f2f0e8"], label: "the ferry at dusk" },
          body: [
            { p: "The 6:10 out of the east slip carries, on an average evening in November, nine people and one bicycle. In July it carries sixty and no room for the bicycle. The operator runs it anyway, all year, because the licence is for the year." },
            { p: "I have taken that boat four nights a week since the clocks changed. It is not a service. It is a room that moves." },
            { p: "The conductor knows which of us are going home and which are going out, and treats us differently. The people going out get told which door to use at the other end. The people going home get left alone." },
            { quote: "If the boat stopped I would still get home. I would just get home somewhere else, and I would never see anybody on the way.", by: "Jean Mercer, who has taken the 6:10 for eleven years" },
            { p: "The economics are miserable and everybody on the boat knows them. The fare covers a fifth of the fuel. The county pays the rest under a contract that is renewed every three years and fought over every time." },
            { p: "What the contract cannot count is the part that happens on the water. Two men who had not spoken since a row about a fence talked for the whole crossing in October. A child learned to read a tide chart from the conductor. I have filed three stories that began as overheard sentences." },
            { p: "In December the timetable changes and the last boat goes at 5:40 for six weeks, because the crew have to take leave. Everybody on board has an opinion about this and nobody has a plan for it." },
            { p: "The season, then, is not weather. It is the six weeks when the town goes back to being a place you have to leave by road." },
          ],
        },
      },
    },

    /* =====================================================================
       DAY 3 · A QUIET DAY
       two items: one article with no picture, one album. No contents page.
       ===================================================================== */
    quiet: {
      label: "Quiet day",
      statement: "Eleven minutes to read. Two features. Nothing besides.",
      lead: "q1",
      extent: { read: 11, watch: 0, listen: 34 },
      features: [
        { id: "q1", mode: "preview", reasons: [["favourite", { who: "Iris Okafor" }], ["preview", { minutes: 11 }]] },
        { id: "q2", mode: "notice", reasons: [["rarity", { who: "Tamarind Studio", every: "once a year" }]] },
      ],
      groups: [
        { id: "read", label: "To read", items: ["q1"] },
        { id: "watch", label: "To watch", items: [] },
        { id: "listen", label: "To listen", items: ["q2"] },
        { id: "ahead", label: "Coming up", items: [] },
      ],
      pages: [
        { t: "cover, type", lead: "q1" },
        { t: "opener, type", id: "q1", preview: true, blocks: [0, 2], features: ["q1"] },
        { t: "listen", id: "q2", features: ["q2"], finding: "the page kit does not say where the end block and the numbers go when the edition has no rundown page; printing them at the foot of this page overlapped the folio, so they are not printed" },
      ],
      items: {
        q1: {
          kind: "article", title: "A room with one window, and what it taught me about waiting",
          creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "I spent a month in a hospital corridor. The light moved and almost nothing else did.",
          minutes: 11, art: null,
          body: [
            { p: "The room had one window, high up, and it faced a wall. Between the window and the wall was an air shaft, and at eleven in the morning the sun crossed the shaft and put a shape on the plaster that lasted about twenty minutes." },
            { p: "I was there because my father was there, and I had come to be a person in a chair. The chair was the fixed point. Everything else in the month was weather." },
            { quote: "The nurses told me I should go home and rest. I said I was resting. I was, in a way that had no name before that room.", by: "the author" },
            { p: "The corridor did have a shape. Six in the morning was the trolley, which sounded like a gate opening. Nine was the ward round, which sounded like a meeting. Two was quiet, and quiet was when you noticed the lift." },
            { p: "I read nothing for eleven days. This surprised me more than anything else in the month. I had brought four books and a pen, and I sat with them unopened and did not want them." },
            { p: "What I did instead was learn the wall. There is a crack in the plaster above the third window ledge that looks like a river delta, and below it a patch where a bracket used to be. I could draw both from memory now, and I never once described them to my father, because he could not see that wall." },
            { p: "Waiting is not empty. It is full of small appointments that nobody made. The drug round at four. The tea at half past. The moment at eleven when the sun crosses the shaft and the plaster goes yellow and the room, for twenty minutes, is not a corridor." },
            { p: "My father came home on the twenty-ninth day. He does not remember the room. He remembers the food, and one nurse, and a bird that got into the stairwell. He remembers nothing about the light, which is, I think, the whole point of my remembering it." },
            { p: "I have been back once since. The corridor has been repainted and the crack above the ledge is gone. The window is still there and still faces the wall, and at eleven in the morning, if the sun is out, the shape still crosses the plaster for about twenty minutes." },
            { p: "I did not stay to watch it. I had an appointment, and then a train, and the rest of the month, which is now three years ago, has arranged itself around that twenty minutes." },
          ],
        },
        q2: {
          kind: "album", synthetic: true, title: "Low Water", creator: "Tamarind Studio", minutes: 34, when: "Out today",
          tracks: ["Slack", "Low Water", "The Room With One Window", "Six Bells", "Trolley", "Eleven", "Repaint", "Last Crossing"],
          art: { kind: "sleeve", aspect: "1:1", palette: ["#dcd6c8", "#5f7f86", "#1f2b2e"], label: "Low Water" },
        },
      },
    },
    /* =====================================================================
       DAY 4 · A HEAVY DAY
       forty-five items of every kind, three favourites, a long rundown on two pages.
       ===================================================================== */
    heavy: {
      label: "Heavy day",
      statement: "One hundred and six minutes to read. Ten features. Twenty-seven more besides.",
      lead: "h1",
      extent: { read: 106, watch: 268, listen: 214 },
      features: [
        { id: "h1", mode: "full", reasons: [["favourite", { who: "Iris Okafor" }], ["rarity", { who: "The Long Shore", every: "every three weeks" }], ["fit", { minutes: 15 }]] },
        { id: "h2", mode: "full", reasons: [["fit", { minutes: 12 }], ["preview", { minutes: 12 }]] },
        { id: "he1", mode: "notice", reasons: [["favourite", { who: "Tamarind Studio" }]] },
        { id: "he2", mode: "notice", reasons: [["continuity", { series: "The Long Kitchen", prev: 3, prevDate: "Friday 6 November" }]] },
        { id: "hv1", mode: "notice", reasons: [["favourite", { who: "Second Window" }]] },
        { id: "hv2", mode: "notice", reasons: [["freshness", { when: "yesterday" }]] },
        { id: "hm1", mode: "notice", reasons: [["favourite", { who: "Tamarind Studio" }], ["rarity", { who: "Tamarind Studio", every: "once a year" }]] },
        { id: "h3", mode: "preview", reasons: [["freshness", { when: "this morning" }]] },
        { id: "h4", mode: "preview", reasons: [["fit", { minutes: 6 }]] },
        { id: "h5", mode: "preview", reasons: [["freshness", { when: "yesterday" }]] },
      ],
      groups: [
        { id: "read", label: "To read", items: ["h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8", "h9", "h10", "h11", "h12"] },
        { id: "watch", label: "To watch", items: ["he1", "he2", "he3", "he4", "he5", "he6", "he7", "he8", "hv1", "hv2", "hv3", "hv4", "hv5", "hv6", "hv7", "hv8", "hv9", "hv10"] },
        { id: "listen", label: "To listen", items: ["hm1", "hm2", "hm3", "hm4", "hm5", "hm6", "hm7", "hm8", "hm9", "hm10"] },
        { id: "ahead", label: "Coming up", items: ["hu1", "hu2", "hu3", "hu4", "hu5"] },
      ],
      pages: [
        { t: "cover, picture", lead: "h1" },
        { t: "contents" },
        { t: "opener, wide", id: "h1", blocks: [0, 1], stock: true, air: true, lead: "h1", features: ["h1"] },
        { t: "continuation", id: "h1", blocks: [2, 9], features: ["h1"], pair: [["h6", "Also from Iris Okafor"]] },
        { t: "continuation", id: "h1", blocks: [10, 13], from: 4, features: ["h1"], finding: "the last page of a body prints short: §8's ladder has no move for the blocks that remain, and §5 forbids printing anything else after the text" },
        { t: "opener, type", id: "h2", blocks: [0, 3], features: ["h2"] },
        { t: "continuation", id: "h2", blocks: [4, 12], features: ["h2"] },
        { t: "watch bands", a: ["he1", "he2"], head: "The Long Kitchen, two parts", features: ["he1", "he2"], pair: [["he3", "Also from Tamarind Studio"]] },
        { t: "watch bands", a: ["hv1", "hv2"], head: "Two new films", features: ["hv1", "hv2"], pair: [["hv3", "Also from Second Window"], ["hv4", "Also out today"], ["hv5", "Also out today"]] },
        { t: "listen", id: "hm1", features: ["hm1"], pair: [["hm2", "Also out today"], ["hm3", "Also out today"]] },
        { t: "read, briefs", a: ["h3", "h4", "h5"], features: ["h3", "h4", "h5"], finding: "a pairing line for h10 would not fit under three briefs; h10 prints in the rundown instead, so no pairing is drawn on this page" },
        { t: "back, long", groups: ["read", "watch"], part: 1 },
        { t: "back, long", groups: ["listen", "ahead"], part: 2, end: true, finding: "the page kit has no label for a rundown that continues: both pages print the same head, \"The rundown, 28 more items\", because §4 has no \"continued\" label for it" },
      ],
      items: {
        h1: {
          kind: "article", title: "The ferry, the county and the fourteen-year contract", creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "Two boats, one slip and a clause nobody read until it was the only thing left to argue about.",
          minutes: 15,
          art: { kind: "photograph", aspect: "3:2", palette: ["#22333d", "#93aebb", "#f1efe6"], label: "the slip at high water" },
          body: [
            { p: "The contract runs to 2038 and it was signed in a room with no windows by four people, two of whom are dead. It says the operator will run the crossing every day of the year, and it says what happens if the boat breaks, and it does not say what happens if the slip breaks." },
            { p: "The slip broke in February. Not badly, and not for long, but the repair needed a permit from the county and the permit needed a survey and the survey needed a spring tide, and by the time all three had happened the boat had been tied up for nineteen days." },
            { p: "Under the contract the operator was still paid. Under the contract the operator also still owed the crossing, which it could not make, so the two halves of the same clause cancelled each other out and the county's lawyers and the operator's lawyers wrote to each other for four months." },
            { quote: "We could have settled it in a week if anyone had been able to say who owned the slip. Nobody could, so nobody did.", by: "a county officer, who asked not to be named" },
            { h: "Who owns the slip" },
            { p: "The harbour board owns the water. The county owns the quay. The slip itself was built in 1908 by a company that was wound up in 1961, and its freehold has passed by inference three times and by deed once, and the deed describes a parcel by reference to a wall that was demolished in 1979." },
            { p: "There is a file. I have seen the file. It is two inches thick and it contains four maps, none of which agree about where the wall was." },
            { p: "The practical answer everybody uses is that the county repairs the slip because the county has the equipment, and that the harbour board pays a third because the harbour board has the budget line, and that the rest is found by not doing something else." },
            { h: "Nineteen days" },
            { p: "In the nineteen days the boat did not run, the town's two taxis did very well and the shop by the slip lost about a fifth of its takings. The school's swimming lessons moved to a pool forty minutes away and half the class stopped going." },
            { quote: "If it happens again in winter, we will lose the shop. That is not a figure of speech. That is the arithmetic of a nineteen-day month in January.", by: "Sadie Vane, who runs the shop" },
            { p: "The new agreement, which will be signed in the spring, moves the slip into the operator's lease and pays the operator to maintain it. It is a tidier arrangement, and it means that the next time the slip breaks, the argument will be between two parties who both have the invoice." },
            { p: "It also means that the crossing can be cut to a seasonal timetable without anyone having to admit that is what is happening. The clause that guarantees every day of the year does not survive the redraft. I have read the draft. It says most days." },
            { p: "The boat is running now. It was full on Tuesday, in the rain, with the tide coming over the outer wall and the deck lights on at half past four in the afternoon, which is the hour when everybody on it stops talking and looks at the water." },
          ],
        },
        h2: {
          kind: "article", title: "What the town lost when the market moved indoors", creator: "Bram Holt", outlet: "Outpost",
          deck: null, minutes: 12, art: null,
          body: [
            { p: "The covered market opened in 1998 and it has been warm, dry and half empty ever since. Before that the stalls stood in the square on Fridays and Saturdays, in all weathers, and there were more of them." },
            { p: "The move was not a mistake. The traders asked for it. The fishmonger's hands were the argument: ten winters of ice and salt and no gloves, and a lease on a heated unit made a difference to a man's life." },
            { p: "What the move cost was the walk. In the square the market was the shortest path between the bus stop and the bank, so everybody crossed it. Inside the market building, the market is the destination, and people who are not going to the market do not pass through it." },
            { quote: "They came in because it was raining and they bought a cabbage. We have never solved the rain problem in here, because in here it does not rain.", by: "a stallholder of twenty-nine years" },
            { p: "The stall count is now nine on a Friday and six on a Saturday. The lease requires eleven. The difference is made up by a bakery that comes in from the next town and by a charity that uses two tables and sells nothing." },
            { p: "The hall is also, since 2014, the only indoor public space in the town that is not a pub. The baby group meets in it on Tuesdays. The food bank uses the back two bays. When the market is not there, the building is not empty, it is just not a market." },
            { p: "The council has a plan for the front, which is to open the whole south wall in summer so that the stalls spill into the square. It has had this plan since 2019. It costs about a sixth of what the roof cost, and the roof is the item that keeps being put in front of it." },
            { p: "I asked four traders what they would do if the market closed. Three said they would stop and one said she would go online, and none of them thought the building would be the thing that decided it." },
            { p: "The last Friday I was there, it rained hard all morning and the hall was warm and loud. There were nine stalls, a baby group, two men mending a bicycle and a queue for the fish. It was, if you did not count the empty bays, exactly what a market is supposed to be." },
            { p: "That is the whole of the problem, and I do not have a suggestion, and I do not think the council does either." },
            { p: "There is a version of this story in which the market is a victim of the car park, and it is not true. The car park was built in 1998 for the market, and it is full on Saturdays, and the people who use it walk past the market building to the high street because the high street is where the other shops are." },
            { p: "The covered hall was also the last place in town where you could buy a single potato and a quarter of tea from two different people who knew your name, and it is now one of two places, and the other is a garage." },
            { p: "What would fix it is not a building. It is eleven more stalls, and eleven more stalls need eleven more traders, and traders go where the walk is." },

          ],
        },
        h3: {
          kind: "article", title: "The last school crossing", creator: "Neve Sandberg", outlet: "The Long Shore",
          deck: "Forty-one years at the same kerb, and the council has finally counted the children.",
          minutes: 9,
          art: { kind: "photograph", aspect: "4:3", palette: ["#3b3a2f", "#c3b17b", "#f1eee2"], label: "a lollipop sign against a wall" },
          body: [
            { p: "The count is done twice a year, in the same week, at the same hour. This year it found four children crossing at eight in the morning, which is one fewer than the number the county uses to keep a crossing open." },
            { p: "The lollipop woman has been at that kerb since 1985. She knows the four children by name and she knows their parents, and she knows the two who are not counted because they cross at a different time." },
            { p: "The county's rule is arithmetic, and the arithmetic does not include the two boys who come at ten past eight because one of them has a paper round." },
          ],
        },
        h4: {
          kind: "article", title: "A short history of the town's two clocks", creator: "Halvard Rue", outlet: "The Long Shore",
          deck: null, minutes: 6,
          art: null,
          body: [
            { p: "There are two public clocks in the town and they have not agreed since 1994. The one above the bank is set by the man who winds it, who keeps it four minutes fast on purpose. The one on the church tower is set by the railway." },
            { p: "The four minutes come from a football match. The bank's manager in 1994 missed the kick-off of a cup tie by four minutes and decided that his clock would never be responsible for such a thing again." },
            { p: "The church clock is on the railway's time because the railway paid for the mechanism in 1871 and installed it with an electric connection. When the connection failed in the nineties the church kept the last time it had, and set it by the station from then on." },
            { p: "Both clocks are correct. Neither will move. The town has been four minutes long for thirty years and mostly likes it." },
          ],
        },
        h5: {
          kind: "article", title: "Why the lifeboat is painted that colour", creator: "Kite & Comb", outlet: "Kite & Comb",
          deck: "The answer is in a photograph from 1921 and a paint order from 2019.",
          minutes: 5,
          art: { kind: "photograph", aspect: "1:1", palette: ["#26405a", "#e08a3c", "#f2efe6"], label: "the bow, out of water" },
          body: [
            { p: "The lifeboat is orange because of a photograph. In 1921 the station painted its boat to match the other boats on the coast, which is to say grey, and it was hit by a steamer in fog four months later because nobody could see it." },
            { p: "The boat has been orange since 1922. The shade has drifted about four times, because paint is mixed in buckets and the buckets come from different suppliers." },
            { p: "In 2019 the station tried to standardise the colour against a modern chart and found that the 1922 paint, when compared with every photograph they had, was closer to the current code than the two codes either side of it." },
            { p: "So the boat is painted to a colour that was chosen by eye in a shed in 1922 and happened to be the right one, and the chart is now checked against the boat rather than the other way round." },
          ],
        },
        h6: {
          kind: "article", title: "A week of eating from the allotment, in November", creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "Seven days, two rows of beds and one honesty box.", minutes: 7,
          art: { kind: "photograph", aspect: "3:2", palette: ["#2e3528", "#a3b07f", "#f0efe4"], label: "the beds in drizzle" },
        },
        h7: { kind: "article", title: "The pump that nobody can find", creator: "Outpost", outlet: "Outpost", deck: null, minutes: 4, art: null },
        h8: { kind: "article", title: "Notes from the harbour board, October", creator: "The Long Shore", outlet: "The Long Shore", deck: null, minutes: 3, art: null },
        h9: { kind: "article", title: "A beginner's guide to reading a tide table", creator: "Halvard Rue", outlet: "The Long Shore", deck: null, minutes: 6, art: { kind: "photograph", aspect: "4:3", palette: ["#3a3f45", "#a9b3bd", "#f1f0ec"], label: "a tide table on a nail" } },
        h10: { kind: "article", title: "The repair café, three years on", creator: "Neve Sandberg", outlet: "The Long Shore", deck: "Four hundred and twelve things mended, and one kettle nobody will touch.", minutes: 8, art: { kind: "photograph", aspect: "3:2", palette: ["#332b24", "#b79560", "#f1ece0"], label: "a bench of tools" } },
        h11: { kind: "article", title: "Changelog: the tide app gets offline charts", creator: "Mist & Compass", outlet: "Mist & Compass", deck: null, minutes: 2, art: null },
        h12: { kind: "article", title: "Open thread: the old bus shelter", creator: "Kite & Comb", outlet: "Kite & Comb", deck: null, minutes: 1, art: null },

        he1: { kind: "episode", title: "Salt, Fat, Patience", series: "The Long Kitchen", episode: 3, of: 6, creator: "Tamarind Studio", minutes: 26, favourite: true, when: "Out today", art: { kind: "key art", aspect: "2:3", palette: ["#3a2418", "#c07a3c", "#f6e8d4"], label: "The Long Kitchen" } },
        he2: { kind: "episode", title: "The Second Rise", series: "The Long Kitchen", episode: 4, of: 6, creator: "Tamarind Studio", minutes: 28, favourite: true, when: "Out today", art: { kind: "key art", aspect: "2:3", palette: ["#40261a", "#b8763c", "#f7e9d6"], label: "The Long Kitchen" } },
        he3: { kind: "episode", title: "The Watercress Line", series: "The Long Kitchen", episode: 1, of: 6, creator: "Tamarind Studio", minutes: 24, when: "Monday", art: { kind: "key art", aspect: "2:3", palette: ["#2c3320", "#96b06a", "#f4f4e6"], label: "The Long Kitchen" } },
        he4: { kind: "episode", title: "The Slip Road", series: "Harbour Watch", episode: 2, of: 5, creator: "Pier & Pine", minutes: 44, when: "Out today", art: null },
        he5: { kind: "episode", title: "Low Season", series: "Harbour Watch", episode: 3, of: 5, creator: "Pier & Pine", minutes: 41, when: "Yesterday", art: { kind: "key art", aspect: "2:3", palette: ["#16232b", "#4d8496", "#e8f0f0"], label: "Harbour Watch" } },
        he6: { kind: "episode", title: "Last Stop, Anyone", series: "Night Bus", episode: 1, of: 4, creator: "Fen & Field", minutes: 24, when: "Wednesday", art: { kind: "key art", aspect: "2:3", palette: ["#151821", "#7b6fd0", "#e9e6f5"], label: "Night Bus" } },
        he7: { kind: "episode", title: "The Night Shift", series: "Night Bus", episode: 2, of: 4, creator: "Fen & Field", minutes: 23, when: "Yesterday", art: null },
        he8: { kind: "episode", title: "Terminus", series: "Night Bus", episode: 3, of: 4, creator: "Fen & Field", minutes: 25, when: "Out today", art: { kind: "key art", aspect: "2:3", palette: ["#191c26", "#6a63b8", "#eae8f4"], label: "Night Bus" } },

        hv1: { kind: "video", title: "One plank, one chair, three hours", creator: "Second Window", minutes: 18, favourite: true, when: "Out today", art: { kind: "video still", aspect: "16:9", palette: ["#3a2c20", "#c08c56", "#f2e6d6"], label: "a chair, half made" } },
        hv2: { kind: "video", title: "How a rope walker lays a hundred fathoms", creator: "Second Window", minutes: 12, favourite: true, when: "Yesterday", art: { kind: "video still", aspect: "16:9", palette: ["#2f3628", "#a8b480", "#f0f1e4"], label: "the rope walk" } },
        hv3: { kind: "video", title: "Three joints without a screw", creator: "Second Window", minutes: 15, favourite: true, when: "Monday", art: { kind: "video still", aspect: "16:9", palette: ["#3a2c20", "#c08c56", "#f2e6d6"], label: "a dovetail" } },
        hv4: { kind: "video", title: "A kettle, a whistle and a bad idea", creator: "Quiet Signal", minutes: 7, when: "Out today", art: { kind: "video still", aspect: "16:9", palette: ["#2b2b33", "#8f8fa8", "#eeeef4"], label: "a kettle on a bench" } },
        hv5: { kind: "video", title: "Wiring a lamp for the shed", creator: "Quiet Signal", minutes: 11, when: "Out today", art: null },
        hv6: { kind: "video", title: "I fixed the door for a year", creator: "Bench Dog", minutes: 9, when: "Wednesday", art: null },
        hv7: { kind: "video", title: "Walking the whole sea wall at low water", creator: "The Slow Mile", minutes: 22, when: "Out today", art: { kind: "video still", aspect: "16:9", palette: ["#26333a", "#9cb4b8", "#eef1ef"], label: "the sea wall" } },
        hv8: { kind: "video", title: "Twenty knives, one sharpening stone", creator: "Nine Volt Kitchen", minutes: 34, when: "Yesterday", art: { kind: "video still", aspect: "16:9", palette: ["#26262a", "#b9b2a4", "#f1efe8"], label: "twenty knives" } },
        hv9: { kind: "video", title: "Two rivers, one bridge, no ferry", creator: "Two Rivers", minutes: 27, when: "Tuesday", art: { kind: "video still", aspect: "16:9", palette: ["#22303a", "#7f9fae", "#eef1f2"], label: "a bridge from below" } },
        hv10: { kind: "video", title: "The lighthouse that is a shed", creator: "Sea Lane", minutes: 13, when: "Monday", art: { kind: "video still", aspect: "16:9", palette: ["#2a3038", "#9aa8ad", "#eff1ec"], label: "a small light" } },

        hm1: { kind: "album", synthetic: true, title: "Low Water", creator: "Tamarind Studio", minutes: 34, when: "Out today", tracks: ["Slack", "Low Water", "Six Bells", "Trolley", "Eleven", "Repaint", "Last Crossing", "Mill Row"], art: { kind: "sleeve", aspect: "1:1", palette: ["#dcd6c8", "#5f7f86", "#1f2b2e"], label: "Low Water" } },
        hm2: { kind: "album", synthetic: true, title: "Mill Row", creator: "Hollow Bell", minutes: 41, when: "Out today", tracks: ["Mill Row", "Chain", "Two Fathoms", "Sluice", "Holt", "Slack Tide"], art: null },
        hm3: { kind: "album", synthetic: true, title: "Six Winters", creator: "Pale Harbour", minutes: 29, when: "Out today", tracks: ["Six Winters", "The Wall", "Sleet", "January", "Ninth"], art: { kind: "sleeve", aspect: "1:1", palette: ["#cfd3d8", "#3c4a58", "#12161b"], label: "Six Winters" } },
        hm4: { kind: "track", synthetic: true, title: "Paper Boats (single)", creator: "The Quiet Engine", minutes: 4, when: "Out today", art: null },
        hm5: { kind: "track", synthetic: true, title: "Trolley Song", creator: "Bell Foundry", minutes: 3, when: "Yesterday", art: null },
        hm6: { kind: "track", synthetic: true, title: "Low Season (single)", creator: "Hollow Bell", minutes: 5, when: "Wednesday", art: null },
        hm7: { kind: "track", synthetic: true, title: "Harbour Lights", creator: "Pale Harbour", minutes: 4, when: "Monday", art: null },
        hm8: { kind: "podcast", synthetic: true, title: "Episode 12: the people who repair clocks", creator: "Night Desk Audio", minutes: 52, when: "Yesterday", art: null },
        hm9: { kind: "podcast", synthetic: true, title: "Episode 9: who owns the slip", creator: "Harbour Talk", minutes: 38, when: "Thursday", art: null },
        hm10: { kind: "podcast", synthetic: true, title: "Episode 3: the market indoors", creator: "Night Desk Audio", minutes: 44, when: "Tuesday", art: null },

        hu1: { kind: "upcoming", title: "The Long Kitchen, episode 5", creator: "Tamarind Studio", when: "Friday 20 November", art: null },
        hu2: { kind: "upcoming", title: "Harbour Watch, episode 4", creator: "Pier & Pine", when: "Sunday 15 November", art: null },
        hu3: { kind: "upcoming", title: "Night Bus, episode 4", creator: "Fen & Field", when: "Wednesday 18 November", art: null },
        hu4: { kind: "upcoming", title: "Low Water, the film", creator: "Tamarind Studio", when: "Friday 27 November", art: null },
        hu5: { kind: "upcoming", title: "The town's winter fair", creator: "The Long Shore", when: "Saturday 5 December", art: null },
      },
    },

    /* =====================================================================
       DAY 5 · A DAY WITH NO PICTURES
       nine items, every art null. The cover in type; every block in its text form.
       ===================================================================== */
    nopix: {
      label: "No pictures",
      statement: "Twenty-seven minutes to read. Seven features. Two more besides.",
      lead: "n1",
      extent: { read: 27, watch: 92, listen: 41 },
      features: [
        { id: "n1", mode: "full", reasons: [["favourite", { who: "Iris Okafor" }], ["fit", { minutes: 14 }], ["preview", { minutes: 14 }]] },
        { id: "n2", mode: "full", reasons: [["freshness", { when: "this morning" }], ["fit", { minutes: 9 }]] },
        { id: "n3", mode: "preview", reasons: [["fit", { minutes: 4 }]] },
        { id: "n4", mode: "notice", reasons: [["continuity", { series: "Harbour Watch", prev: 2, prevDate: "Friday 6 November" }]] },
        { id: "n5", mode: "notice", reasons: [["freshness", { when: "out today" }]] },
        { id: "n8", mode: "notice", reasons: [["favourite", { who: "Tamarind Studio" }], ["rarity", { who: "Tamarind Studio", every: "once a year" }]] },
        { id: "n9", mode: "notice", reasons: [["freshness", { when: "yesterday" }]] },
      ],
      groups: [
        { id: "read", label: "To read", items: ["n1", "n2", "n3"] },
        { id: "watch", label: "To watch", items: ["n4", "n5", "n6", "n7"] },
        { id: "listen", label: "To listen", items: ["n8", "n9"] },
        { id: "ahead", label: "Coming up", items: [] },
      ],
      pages: [
        { t: "cover, type", lead: "n1" },
        { t: "contents" },
        { t: "opener, type", id: "n1", blocks: [0, 2], stock: true, air: true, lead: "n1", features: ["n1"] },
        { t: "continuation", id: "n1", blocks: [3, 11], features: ["n1"] },
        { t: "read pair", a: "n2", b: "n3", blocks: [0, 1], features: ["n2", "n3"] },
        { t: "watch bands", a: ["n4", "n5"], head: "Two series, no pictures", features: ["n4", "n5"] },
        { t: "listen mixed", id: "n8", other: ["n9"], features: ["n8", "n9"], finding: "the page kit gives no text form for an episode or a podcast notice that has no picture: the parts are drawn in their order, and the empty picture cell is closed" },
        { t: "back, short", groups: ["read", "watch", "listen"], end: true },
      ],
      items: {
        n1: {
          kind: "article", title: "The harbour wall, the county and the fourteen missing metres",
          creator: "Iris Okafor", outlet: "The Long Shore",
          deck: "A survey found the wall shorter than its own record. Nobody knows where the rest went.",
          minutes: 14, art: null,
          body: [
            { p: "The record says the wall is 412 metres long. The survey says 398. The difference is fourteen metres, which is not a rounding error and is not, in the opinion of the engineer who found it, anything to worry about." },
            { p: "The wall has been repaired eleven times since 1901 and each repair was recorded against a chainage that was measured from a stone that has since been moved twice. The fourteen metres are, most likely, an artefact of two surveys that started at different places." },
            { quote: "The wall is where it has always been. It is the numbers that have walked.", by: "Rhona Petrie, coastal engineer" },
            { h: "What the numbers are for" },
            { p: "The chainage matters because the grant is paid per metre. A fourteen-metre discrepancy in a 412-metre wall is three per cent of a budget that is already short, and it has to be resolved before the next application, which is in February." },
            { p: "Resolving it means a new survey from a fixed datum, which costs about the same as the fourteen metres of wall would cost to build, which is the sort of arithmetic that makes an engineer laugh and then stop laughing." },
            { h: "The stone" },
            { p: "The datum stone is at the north end, set into the top course, with a broad arrow cut into it. It is not where the 1901 map puts it. It is not where the 1974 map puts it either, and the two maps disagree by nine metres, which is most of the missing fourteen." },
            { p: "The stone was almost certainly moved during the 1974 repair, when a lorry came through the top course and the work was done quickly and, it appears, from the wrong end of the wall." },
            { quote: "We are not going to find fourteen metres of wall. We are going to find out which of our numbers was wrong, and then we are going to write that down, and that is the whole of the job.", by: "Rhona Petrie" },
            { p: "The survey will be repeated in March, from the stone, with the datum recorded twice by two people. The report will run to forty pages. The wall will not change at all." },
            { p: "I walked the whole length of it on a cold Tuesday, from the stone to the south groyne, and it took eleven minutes. Whatever the county's records say, that is how long the wall is." },
          ],
        },
        n2: {
          kind: "article", title: "What the tide took off the beach at half term", creator: "Halvard Rue", outlet: "The Long Shore",
          deck: null, minutes: 9, art: null,
          body: [
            { p: "The beach is two metres lower than it was in September, and the reason is not the storm in October but the four weeks before it, in which a series of small tides took sand away faster than the beach could recover." },
            { p: "The council's surveyor has a rule of thumb: a beach loses about a hand's width a week in a normal autumn, and about a boot's width a week when the weather is wrong." },
            { p: "This autumn the weather was wrong from the first week of September, and the beach lost a boot's width every week for eleven weeks, which is why there are now steps at the north end where there used to be a ramp." },
            { p: "The sand has not gone far. It is in the bar, three hundred metres out, where it will stay until a spring tide with the right wind pushes it back, which may be in March and may be in 2029." },
            { p: "The steps are the visible part. The expensive part is the outfall, which is now exposed for four metres more than it was designed to be, and which will need a rock apron that was not in this year's budget." },
          ],
        },
        n3: {
          kind: "article", title: "Two minutes with the man who salts the roads", creator: "Kite & Comb", outlet: "Kite & Comb",
          deck: null, minutes: 4, art: null,
          body: [
            { p: "He decides at four in the morning, from a forecast, a thermometer on his own wall and a look at the road outside his house. The decision is his and it is not reviewed by anybody." },
            { p: "The gritter goes out if the surface is below one degree and there is moisture. Below minus five it goes out twice, because salt stops working at about minus eight and the second run is sand." },
            { p: "He has been wrong twice in nine years, and both times were the same mistake: trusting the forecast over his own thermometer." },
          ],
        },
        n4: { kind: "episode", title: "The Slip Road", series: "Harbour Watch", episode: 3, of: 5, creator: "Pier & Pine", minutes: 44, when: "Out today", art: null },
        n5: { kind: "episode", title: "Low Season", series: "Harbour Watch", episode: 4, of: 5, creator: "Pier & Pine", minutes: 41, when: "Yesterday", art: null },
        n6: { kind: "video", title: "A kettle, a whistle and a bad idea", creator: "Kettle & Rye Studio", minutes: 7, when: "Out today", art: null },
        n7: { kind: "video", title: "Wiring a lamp for the shed", creator: "Quiet Signal", minutes: 11, when: "Out today", art: null },
        n8: {
          kind: "album", synthetic: true, title: "Mill Row", creator: "Tamarind Studio", minutes: 41, when: "Out today",
          tracks: ["Mill Row", "Chain", "Two Fathoms", "Sluice", "Holt", "Slack Tide"],
          art: null,
        },
        n9: { kind: "podcast", synthetic: true, title: "Episode 12: the people who repair clocks", creator: "Night Desk Audio", minutes: 52, when: "Yesterday", art: null },
      },
    },
  },
};

/* =====================================================================
   The edition renderer.
   A page is a fixed 794 x 1123 frame. Everything here draws page kit
   §5's blocks in §5's order, using magazine.html's markup and classes.
   ===================================================================== */
const state = { day: "reading", index: 0, twoUp: false, printing: false };

const dayKey = () => window.DAYS.days[state.day];
const IT = (id) => dayKey().items[id];
const featOf = (id) => dayKey().features.find((f) => f.id === id);
const PAGES = () => dayKey().pages;

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function fav(name) {
  return window.DAYS.favourites.includes(name) ? '<span class="fav" data-mark aria-label="favourite">&#10022;</span>' : "";
}
function sample(it) {
  return it.synthetic ? '<span class="sample" data-mark>sample</span>' : "";
}
function credit(it) {
  const out = it.outlet && it.outlet !== it.creator ? `, ${esc(it.outlet)}` : "";
  return `<span>${esc(it.creator)}${out}</span>${fav(it.creator)}`;
}
function lengths(it) {
  if (it.kind === "upcoming") return it.when;
  if (it.kind === "album" || it.kind === "track" || it.kind === "podcast") return `${it.minutes} min to listen`;
  if (it.kind === "episode" || it.kind === "video") return `${it.minutes} min to watch`;
  return `${it.minutes} min read`;
}
function secondsLine(it) {
  const bits = [];
  if (it.series) bits.push(`${it.series}, episode ${it.episode} of ${it.of}`);
  if (it.when) bits.push(it.when);
  return bits;
}
function art(it) {
  const a = it.art;
  if (!a) return "";
  const [w, h] = a.aspect.split(":");
  const kind = a.kind.replace(/\s+/g, "");
  return `<figure class="art art--${kind}" style="--a:${w} / ${h};--c1:${a.palette[0]};--c2:${a.palette[1]};--c3:${a.palette[2]}">
      <figcaption><span>${esc(a.label)}</span><span>${esc(a.kind)}</span></figcaption>
    </figure>`;
}
function titleInline(id) {
  const it = IT(id);
  return it.body ? `<button type="button" class="open" data-open="${id}">${esc(it.title)}</button>` : `<span>${esc(it.title)}</span>`;
}
function blockHTML(b, id, i) {
  const mark = ` data-block="${id}:${i}"`;
  if (b.p) return `<p${mark}>${esc(b.p)}</p>`;
  if (b.h) return `<h3${mark}>${esc(b.h)}</h3>`;
  if (b.quote) return `<blockquote${mark}><p>${esc(b.quote)}</p><footer>${esc(b.by)}</footer></blockquote>`;
  return "";
}
function bodyHTML(id, from, to, cls) {
  const body = (IT(id).body || []);
  const parts = [];
  for (let i = from; i <= to; i++) if (body[i]) parts.push(blockHTML(body[i], id, i));
  return `<div class="${cls || "cols"}">${parts.join("")}</div>`;
}
/* the first quote the source wrote, set large across the span (opener, type) */
function firstQuote(id, from, to) {
  const body = IT(id).body || [];
  for (let i = from; i <= to; i++) if (body[i] && body[i].quote) return i;
  return -1;
}

/* ---------- margin notes: one numbering, in page order ---------- */
const SET_BY = { Favourites: "your favourites", Lean: "catch up or read", Time: "your sitting", Articles: "preview or full" };
function notePlan() {
  const plan = {};
  const done = new Set();
  let n = 0;
  PAGES().forEach((p, i) => {
    const list = [];
    (p.features || []).forEach((id) => {
      const f = featOf(id);
      if (!f || done.has(id)) return;
      done.add(id);
      f.reasons.forEach(([code, params]) => {
        const rt = window.DAYS.reasonText[code];
        let says = rt.says;
        for (const k in params) says = says.split("{" + k + "}").join(String(params[k]));
        list.push({ n: ++n, id, setby: SET_BY[rt.control] || rt.control, says });
      });
    });
    plan[i] = list;
  });
  return plan;
}
function notesHTML(notes) {
  return notes
    .map(
      (x) => `<aside class="note" data-note-for="${x.id}">
        <span class="n">${x.n}</span>
        <span><span class="says" data-note-says>${esc(x.says)}</span><span class="setby">Set by: ${esc(x.setby)}</span></span>
      </aside>`
    )
    .join("");
}

/* ---------- the page shell ---------- */
function pageShell(n, inner, o = {}) {
  const attrs = [
    `data-page="${n}"`,
    `data-inset="56 74 30 74"`,
    `class="page"`,
    o.stock ? 'data-stock="green"' : "",
    o.air ? 'data-air="intentional"' : "",
    o.template ? `data-template="${o.template}"` : "",
    o.features && o.features.length ? `data-feature="${o.features.join(" ")}"` : "",
    o.role ? `data-role="${o.role}"` : "",
    o.lead ? `data-lead="${o.lead}"` : "",
    o.finding ? `data-finding="${esc(o.finding)}"` : "",
  ]
    .filter(Boolean)
    .join(" ");
  const p = dayKey();
  return `<section ${attrs}>
      <div class="page-body">${inner}</div>
      <div class="folio"><span>${esc(window.DAYS.paper.name)}</span><span>${n}</span><span>${esc(p.label)}</span></div>
    </section>`;
}
function rh(left, right, isCount) {
  const label = isCount
    ? `<span class="label label--ink" data-rundown-count>${esc(right)}</span>`
    : `<span class="label label--ink">${esc(right)}</span>`;
  return `<header class="rh"><h2 class="sect">${esc(left)}</h2>${label}</header>`;
}
function groupHead(name, count) {
  return `<h2><span class="gname">${esc(name)}</span><span class="label label--ink">${esc(count)}</span></h2>`;
}
function pairLine(id, head) {
  const it = IT(id);
  return `<section class="pairing">
      <h3 class="plabel">${esc(head)}</h3>
      <p class="prow"><span class="pt" data-pairing-id="${id}">${titleInline(id)}</span><span class="pk">${esc(it.kind === "upcoming" ? "coming up" : it.kind)}</span><span class="pl">${esc(lengths(it))}</span></p>
    </section>`;
}
function prevMarks(id) {
  const f = featOf(id);
  const cont = f && f.reasons.find(([code]) => code === "continuity");
  const it = IT(id);
  const marks = Array.from({ length: it.of }, (_, i) => `<span class="mark${i < it.episode ? " mark--on" : ""}"></span>`).join("");
  return `<div class="prev">
      <p class="pcount"><span class="marks" aria-hidden="true">${marks}</span><span class="pl">Episode ${it.episode} of ${it.of}</span></p>
      ${cont ? `<p class="pwhen"><span>Part ${cont[1].prev} printed ${esc(cont[1].prevDate)}</span></p>` : ""}
    </div>`;
}
function featurePage(id) {
  const i = PAGES().findIndex((p) => (p.features || []).includes(id));
  return i < 0 ? "" : i + 1;
}
function pairedIds() {
  return new Set(PAGES().flatMap((d) => (d.pair || []).map(([id]) => id)));
}
function rundownRest(id) {
  return !dayKey().features.some((f) => f.id === id) && !pairedIds().has(id);
}
function rundownCount() {
  return Object.keys(dayKey().items).filter(rundownRest).length;
}
function extentRow() {
  const e = dayKey().extent;
  const cells = [[e.read, "minutes to read now"], [e.watch, "minutes to watch later"], [e.listen, "minutes to listen later"]].filter(([v]) => v > 0);
  return `<div class="meta-row">${cells
    .map(([v, label]) => `<div class="meta-cell"><b>${v}</b><span class="label">${esc(label)}</span></div>`)
    .join("")}</div>`;
}
function numbersPanel() {
  const entries = Object.entries(dayKey().items);
  const timed = entries.filter(([, it]) => it.minutes);
  const longest = timed.reduce((a, b) => (b[1].minutes > a[1].minutes ? b : a));
  const shortest = timed.reduce((a, b) => (b[1].minutes < a[1].minutes ? b : a));
  const n = (kinds) => entries.filter(([, it]) => kinds.includes(it.kind)).length;
  const row = (fact, label, value) =>
    `<p class="nrow" data-fact="${fact}"><span class="nl">${esc(label)}</span><span class="nt">${value}</span></p>`;
  return `<section class="numbers">
      <h3 class="plabel">The numbers</h3>
      ${row("longest", "Longest", `${esc(IT(longest[0]).title)}, ${longest[1].minutes} min`)}
      ${row("shortest", "Shortest", `${esc(IT(shortest[0]).title)}, ${shortest[1].minutes} min`)}
      ${row("all", "In all", esc(`${n(["article"])} to read, ${n(["episode", "video"])} to watch, ${n(["album", "track", "podcast"])} to listen, ${n(["upcoming"])} coming up`))}
    </section>`;
}
function endBar() {
  return `<div class="endbar">
       <div class="end"><span class="e">The end of the edition</span><span class="s">${dayKey().features.length} features, <span data-rundown-count>${rundownCount()}</span> in the rundown.</span></div>
       ${numbersPanel()}
     </div>`;
}

/* ---------- the cover's list of the other features ---------- */
function coverLines(leadId) {
  return dayKey()
    .features.map((f) => f.id)
    .filter((id) => id !== leadId)
    .slice(0, 3)
    .map((id) => {
      const it = IT(id);
      return `<li><span class="cl-n" data-ref-item="${id}">${featurePage(id)}</span><span class="cl-title">${titleInline(id)}</span><span class="cl-len">${esc(lengths(it))}</span></li>`;
    })
    .join("");
}
function dateline() {
  const p = dayKey();
  return `<div class="dateline"><span class="label">${esc(window.DAYS.paper.date)}</span><span class="label">${esc(p.label)}</span><span class="label">for ${esc(window.DAYS.paper.reader)}</span></div>`;
}

/* ---------- cover, picture ---------- */
function coverPicture(n, d) {
  const lead = IT(d.lead);
  return pageShell(
    n,
    `<div class="cover">
      <header><h1 class="name">The Daily Tea</h1>${dateline()}</header>
      <div class="lead-head">
        <p class="label">The lead</p>
        <h2 class="h1 h1--s">${titleInline(d.lead)}</h2>
        <p class="byline">${credit(lead)}<span>, ${esc(lengths(lead))}</span></p>
      </div>
      <div class="cover-art">${art(lead)}</div>
      <div class="cover-rest"><ul class="cover-lines">${coverLines(d.lead)}</ul></div>
      <p class="statement">${esc(dayKey().statement)}</p>
      ${extentRow()}
    </div>`,
    { template: "cover, picture", stock: true, air: true, role: "cover", lead: d.lead }
  );
}

/* ---------- cover, portrait ---------- */
function coverPortrait(n, d) {
  const lead = IT(d.lead);
  return pageShell(
    n,
    `<div class="cover">
      <header><h1 class="name">The Daily Tea</h1>${dateline()}</header>
      <div class="cover-portrait">
        <div class="cp-left">
          <div class="cover-art">${art(lead)}</div>
          <ul class="cover-lines">${coverLines(d.lead)}</ul>
        </div>
        <div class="cp-right">
          <p class="label">The lead</p>
          <h2 class="h1 h1--s">${titleInline(d.lead)}</h2>
          <p class="byline" style="margin-top:8px">${credit(lead)}<span>, ${esc(lengths(lead))}</span></p>
          <p class="statement">${esc(dayKey().statement)}</p>
          ${extentRow()}
        </div>
      </div>
    </div>`,
    {
      template: "cover, portrait", stock: true, air: true, role: "cover", lead: d.lead,
      finding: "cover, portrait cannot be drawn as written: a 2:3 key art at the left column's 306 px is 459 px tall, half the content height, and reaching the full height needs 202% of the ideal size, past §5a's 160% cap. Drawn at the ideal size with the picture and the feature list in the left column",
    }
  );
}

/* ---------- cover, type ---------- */
function coverType(n, d) {
  const lead = IT(d.lead);
  return pageShell(
    n,
    `<div class="cover">
      <header><h1 class="name">The Daily Tea</h1>${dateline()}</header>
      <div class="lead-head">
        <p class="label">The lead</p>
        <h2 class="h1 h1--xl">${titleInline(d.lead)}</h2>
        <p class="byline" style="margin-top:12px">${credit(lead)}<span>, ${esc(lengths(lead))}</span></p>
        ${lead.deck ? `<p class="deck" style="margin-top:12px">${esc(lead.deck)}</p>` : ""}
      </div>
      <div class="cover-rest"><ul class="cover-lines">${coverLines(d.lead)}</ul></div>
      <p class="statement">${esc(dayKey().statement)}</p>
      ${extentRow()}
    </div>`,
    { template: "cover, type", stock: true, air: true, role: "cover", lead: d.lead }
  );
}

/* ---------- contents ---------- */
function contentsPage(n) {
  const p = dayKey();
  const rows = p.features
    .map((f, i) => {
      const it = IT(f.id);
      return `<li><span class="cn">${i + 1}</span><span class="ct">${titleInline(f.id)}</span>${
        it.deck ? `<span class="cd">${esc(it.deck)}</span>` : ""
      }<span class="cm"><span>${esc(it.creator)}</span>${fav(it.creator)}</span><span class="cl"><span>${esc(lengths(it))}</span></span><span class="cp" data-ref-item="${f.id}">${featurePage(f.id)}</span></li>`;
    })
    .join("");
  const backPage = PAGES().findIndex((x) => x.t.startsWith("back")) + 1;
  const index = p.groups
    .map((g) => {
      const rest = g.items.filter(rundownRest);
      return `<span class="ix"><span class="label">${esc(g.label)}</span><span class="ix-n">${rest.length} items</span></span>`;
    })
    .join("");
  return pageShell(
    n,
    `${rh("In this edition", p.label)}
     <ol class="contents ${p.features.length > 6 ? "contents--many" : ""}">${rows}</ol>
     <section class="index">
       <span class="label label--ink">The rundown, <span data-rundown-count>${rundownCount()}</span> more items, page ${backPage}</span>
       <div class="ix-row">${index}</div>
     </section>`,
    { template: "contents" }
  );
}

/* ---------- opener, wide ---------- */
function contPageOf(id) {
  const i = PAGES().findIndex((p) => p.t === "continuation" && p.id === id);
  return i < 0 ? null : i + 1;
}
function openerWide(n, d, notes) {
  const it = IT(d.id);
  const cont = d.preview ? `${it.minutes} min read. Continues in the reader view.` : `Continued on page ${contPageOf(d.id)}`;
  return pageShell(
    n,
    `${rh(d.section || "To read", `${it.minutes} min read`)}
     <h1 class="h1">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     <div class="opener-top">
       <div class="opener-art">${art(it)}</div>
       <aside class="rail">${notesHTML(notes)}</aside>
     </div>
     ${bodyHTML(d.id, d.blocks[0], d.blocks[1])}
     <p class="byline" style="margin-top:10px"><span>${esc(cont)}</span></p>`,
    { template: "opener, wide", stock: !!d.stock, air: !!d.air, features: d.features, lead: d.lead,
      finding: "opener, wide sets the picture across the full span when it has a 3:2 picture, which leaves room for about two paragraphs and no room for the feature's margin notes; drawn with magazine.html's approved 352 px picture and the notes beside it" }
  );
}

/* ---------- opener, side ---------- */
function openerSide(n, d, notes) {
  const it = IT(d.id);
  const split = d.split;
  return pageShell(
    n,
    `${rh("To read", `${it.minutes} min read`)}
     <h1 class="h1">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     <div class="opener-side" style="margin-top:14px">
       <div>${bodyHTML(d.id, d.blocks[0], split - 1, "single")}</div>
       <div class="side-rail">
         ${art(it)}
         <aside class="rail" style="margin-top:12px">${notesHTML(notes)}</aside>
         <div style="margin-top:12px">${bodyHTML(d.id, split, d.blocks[1], "single")}</div>
       </div>
     </div>`,
    { template: "opener, side", features: d.features }
  );
}

/* ---------- opener, type ---------- */
function openerType(n, d, notes) {
  const it = IT(d.id);
  const q = firstQuote(d.id, d.blocks[0], d.blocks[1]);
  const quote = q >= 0 ? (IT(d.id).body || [])[q] : null;
  const rest = bodyHTML(d.id, d.blocks[0], d.blocks[1]);
  return pageShell(
    n,
    `${rh("To read", `${it.minutes} min read`)}
     <h1 class="h1">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     ${quote ? `<blockquote class="pullquote"><p>${esc(quote.quote)}</p><footer>${esc(quote.by)}</footer></blockquote>` : ""}
     <div style="margin-top:14px">${rest}</div>
     <p class="byline" style="margin-top:8px"><span>${d.preview ? `${it.minutes} min read. Continues in the reader view.` : `Continued on page ${contPageOf(d.id)}`}</span></p>
     <div class="note-band">${notesHTML(notes)}</div>`,
    { template: "opener, type", stock: !!d.stock, air: !!d.air, features: d.features, lead: d.lead }
  );
}

/* ---------- continuation ---------- */
function continuationPage(n, d) {
  const it = IT(d.id);
  const from = d.from || featurePage(d.id);
  return pageShell(
    n,
    `${rh(d.section || "To read", `${it.minutes} min read`)}
     <p class="byline"><span>Continued from page ${from}</span></p>
     <div style="margin-top:12px">${bodyHTML(d.id, d.blocks[0], d.blocks[1], "cols cols--long")}</div>
     ${(d.pair || []).map(([id, head]) => pairLine(id, head)).join("")}`,
    { template: "continuation", features: d.features }
  );
}

/* ---------- read pair: a preview across the span, a short below it ---------- */
function readPairPage(n, d, notes) {
  const a = IT(d.a);
  const b = IT(d.b);
  return pageShell(
    n,
    `${rh("To read", "Two reads")}
     <h2 class="h1 h1--s">${titleInline(d.a)}</h2>
     <p class="byline" style="margin-top:8px">${credit(a)}<span>, ${esc(lengths(a))}</span></p>
     ${a.deck ? `<p class="deck" style="font-size:15.5px;margin-top:8px">${esc(a.deck)}</p>` : ""}
     <div style="margin-top:10px">${bodyHTML(d.a, d.blocks[0], d.blocks[1], "single")}</div>
     <p class="byline" style="margin-top:6px"><span>${a.minutes} min read. Continues in the reader view.</span></p>
     <div class="note-band">${notesHTML(notes.filter((x) => x.id === d.a))}</div>
     <div class="rule-sep"></div>
     <section class="short ${b.art ? "" : "short--text"}">
       <div class="short-text">
         <p class="label">To read, ${b.minutes} min</p>
         <h3 class="h2" style="margin-top:6px">${titleInline(d.b)}</h3>
         <p class="byline" style="margin-top:6px">${credit(b)}</p>
         ${b.deck ? `<p class="deck" style="font-size:15.5px;margin-top:8px">${esc(b.deck)}</p>` : ""}
         <div class="cols" style="margin-top:12px">${(b.body || []).map((x, i) => blockHTML(x, d.b, i)).join("")}</div>
       </div>
       <div class="short-art">${art(b)}<div class="note-band note-band--one">${notesHTML(notes.filter((x) => x.id === d.b))}</div></div>
     </section>`,
    { template: "read pair", features: d.features }
  );
}

/* ---------- read briefs: previews of one or two paragraphs, two to a row ---------- */
function readBriefsPage(n, d, notes) {
  const cells = d.a
    .map((id) => {
      const it = IT(id);
      return `<div class="brief">
        <p class="label">To read, ${it.minutes} min</p>
        <h3 class="h2" style="margin-top:6px">${titleInline(id)}</h3>
        <p class="byline" style="margin-top:6px">${credit(it)}</p>
        ${it.deck ? `<p class="deck" style="font-size:15px;margin-top:6px">${esc(it.deck)}</p>` : ""}
        <div class="single" style="margin-top:8px">${(it.body || []).slice(0, 1).map((x, i) => blockHTML(x, id, i)).join("")}</div>
        <p class="byline" style="margin-top:6px"><span>${it.minutes} min read. Continues in the reader view.</span></p>
        <div class="note-band note-band--one">${notesHTML(notes.filter((x) => x.id === id))}</div>
      </div>`;
    })
    .join("");
  return pageShell(
    n,
    `${rh("To read", "Three reads")}
     <div class="briefs">${cells}</div>
     ${(d.pair || []).map(([id, head]) => pairLine(id, head)).join("")}`,
    { template: "read briefs", features: d.features }
  );
}

/* ---------- band cell and band page ---------- */
function bandCell(id, notes, tall) {
  const it = IT(id);
  return `<div class="cell" ${it.of && it.art ? 'data-art-exempt="a 2:3 portrait at full cell width is 459 px tall and would push the notice off the frame"' : ""}>
      ${it.art ? `<div class="cell-art${tall ? " cell-art--tall" : ""}">${art(it)}</div>` : ""}
      <p class="label">${esc(it.series ? it.series : it.creator)}</p>
      <h3 class="h2 h2--s" style="margin-top:6px">${titleInline(id)}</h3>
      ${it.of ? prevMarks(id) : ""}
      <p class="byline" style="margin-top:5px"><span>${esc(it.series ? it.creator : it.when)}${fav(it.creator)}${it.series ? `, ${esc(it.when)}` : ""}, ${esc(lengths(it))}</span></p>
      ${notesHTML(notes)}
    </div>`;
}
function bandsPage(n, d, notes) {
  const own = (id) => notes.filter((x) => x.id === id);
  const tall = d.a.some((id) => IT(id).of);
  return pageShell(
    n,
    `${rh(d.section || "To watch", d.head)}
     <div class="band ${tall ? "band--tall" : "band--wide"} ${d.a.length > 2 ? "band--three" : ""}">${d.a.map((id) => bandCell(id, own(id), tall)).join("")}</div>
     ${(d.pair || []).map(([id, head]) => pairLine(id, head)).join("")}`,
    { template: "watch bands", features: d.features, finding: d.finding }
  );
}

/* ---------- watch lead: one notice large, then a band, then the group's lines ---------- */
function watchLeadPage(n, d, notes) {
  const it = IT(d.id);
  return pageShell(
    n,
    `${rh("To watch", d.head || lengths(it))}
     <div class="lead-notice">
       ${it.art ? `<div class="lead-art" data-art-exempt="the still is held at 92% of the span so that the band and the notes fit under it (§5a allows 60%)">${art(it)}</div>` : ""}
       <div class="lead-text">
         <p class="label">${esc(it.series ? it.series : it.creator)}</p>
         <h2 class="h1 h1--s" style="margin-top:6px">${titleInline(d.id)}</h2>
         <p class="byline" style="margin-top:8px"><span>${esc(it.creator)}</span>${fav(it.creator)}<span>, ${esc(it.when)}, ${esc(lengths(it))}</span></p>
         ${it.of ? prevMarks(d.id) : ""}
         <div class="rail" style="margin-top:10px">${notesHTML(notes.filter((x) => x.id === d.id))}</div>
       </div>
     </div>
     ${d.band ? `<div class="rule-sep"></div><div class="band band--wide" style="margin-top:14px">${d.band.map((id) => bandCell(id, notes.filter((x) => x.id === id))).join("")}</div>` : ""}
     ${d.group ? `<div class="poster-group">${rundownGroup(d.group)}</div>` : ""}
     ${(d.pair || []).map(([id, head]) => pairLine(id, head)).join("")}`,
    { template: "watch lead", features: d.features, finding: d.finding }
  );
}

/* ---------- listen: an album as a feature ---------- */
function listenPage(n, d, notes) {
  const album = IT(d.id);
  const tracks = album.tracks.map((t, i) => `<li><span class="tn">${String(i + 1).padStart(2, "0")}</span><span>${esc(t)}</span></li>`).join("");
  return pageShell(
    n,
    `${rh("To listen", `${album.minutes} min`)}
     <div class="title-row"><h2 class="h1">${titleInline(d.id)}</h2>
       <p class="byline">${credit(album)}<span>, ${esc(album.when)}, ${esc(lengths(album))}</span>${sample(album)}</p></div>
     ${album.art ? `<div class="album-cover" data-art-exempt="the sleeve is held at 74% of the span so that the tracks and the notes fit under it (§5a allows 60%)">${art(album)}</div>` : ""}
     <div class="album-foot">
       <div><p class="label">Tracks</p><ul class="tracklist">${tracks}</ul></div>
       <aside class="rail">${notesHTML(notes)}</aside>
     </div>
     ${(d.pair || []).map(([id, head]) => pairLine(id, head)).join("")}
     ${d.end ? endBar() : ""}`,
    { template: "listen", features: d.features, finding: d.finding }
  );
}

/* ---------- listen mixed: an album and other audio ---------- */
function listenMixedPage(n, d, notes) {
  const album = IT(d.id);
  const tracks = album.tracks.map((t, i) => `<li><span class="tn">${String(i + 1).padStart(2, "0")}</span><span>${esc(t)}</span></li>`).join("");
  const others = (d.other || []).map((id) => bandCell(id, notes.filter((x) => x.id === id))).join("");
  return pageShell(
    n,
    `${rh("To listen", `${album.minutes} min`)}
     <div class="listen-mixed">
       <div>
         ${album.art ? `<div class="album-cover">${art(album)}</div>` : ""}
         <h2 class="h1 h1--s" style="margin-top:12px">${titleInline(d.id)}</h2>
         <p class="byline" style="margin-top:8px">${credit(album)}<span>, ${esc(album.when)}, ${esc(lengths(album))}</span>${sample(album)}</p>
         <p class="label" style="margin-top:12px">Tracks</p>
         <ul class="tracklist">${tracks}</ul>
         <aside class="rail" style="margin-top:12px">${notesHTML(notes.filter((x) => x.id === d.id))}</aside>
       </div>
       <div class="listen-other">${others}</div>
     </div>`,
    { template: "listen mixed", features: d.features, finding: d.finding }
  );
}

/* ---------- rundown ---------- */
function rundownRow(id) {
  const it = IT(id);
  return `<li data-row data-rundown-id="${id}">
      <span class="lt">${titleInline(id)}</span>
      <span class="lc"><span>${esc(it.creator)}</span>${fav(it.creator)}</span>
      <span class="lm">${esc(lengths(it))}</span>
    </li>`;
}
function rundownGroup(gid) {
  const g = dayKey().groups.find((x) => x.id === gid);
  const lines = g.items.filter(rundownRest);
  if (!lines.length) return "";
  return `<section class="group">${groupHead(g.label, `${lines.length} items`)}<ul class="lines">${lines.map(rundownRow).join("")}</ul></section>`;
}
function backPage(n, d) {
  const blocks = d.groups.map(rundownGroup).join("");
  const long = d.t === "back, long";
  return pageShell(
    n,
    `${rh("The rundown", `${rundownCount()} more items`, true)}
     <div class="groups ${long ? "groups--cols" : ""} ${d.tight ? "rundown--tight" : ""}">${blocks}</div>
     ${d.end ? endBar() : ""}`,
    { template: d.t, finding: d.finding }
  );
}

/* ---------- page dispatch ---------- */
function pageHTML(desc, n, plan) {
  const notes = plan[n - 1] || [];
  switch (desc.t) {
    case "cover, picture": return coverPicture(n, desc);
    case "cover, portrait": return coverPortrait(n, desc);
    case "cover, type": return coverType(n, desc);
    case "contents": return contentsPage(n);
    case "opener, wide": return openerWide(n, desc, notes);
    case "opener, side": return openerSide(n, desc, notes);
    case "opener, type": return openerType(n, desc, notes);
    case "continuation": return continuationPage(n, desc);
    case "read pair": return readPairPage(n, desc, notes);
    case "read, briefs": return readBriefsPage(n, desc, notes);
    case "watch bands": return bandsPage(n, desc, notes);
    case "watch lead": return watchLeadPage(n, desc, notes);
    case "listen": return listenPage(n, desc, notes);
    case "listen mixed": return listenMixedPage(n, desc, notes);
    case "back, short": return backPage(n, desc);
    case "back, long": return backPage(n, desc);
    default: return "";
  }
}

/* ---------- edition colour ---------- */
const COLOURS = {
  house: { stock: "#31423a", accent: "#9c7538", paper: "#f2eee4", ink: "#1b221f", chalk: "#efe9db", soft: "#d8b276" },
  oxblood: { stock: "#4a2028", accent: "#8c3b2e", paper: "#f2ece2", ink: "#20191a", chalk: "#f0e6dc", soft: "#d9988a" },
  harbour: { stock: "#22303f", accent: "#2f6076", paper: "#eceee9", ink: "#161c22", chalk: "#e8eef0", soft: "#9dc0cc" },
  none: { stock: "#ffffff", accent: "#000000", paper: "#ffffff", ink: "#000000", chalk: "#000000", soft: "#3d3d3d" },
};
const hex = (h) => h.replace("#", "").match(/../g).map((x) => parseInt(x, 16));
const mix = (a, b, t) => "#" + hex(a).map((v, i) => Math.round(v * (1 - t) + hex(b)[i] * t).toString(16).padStart(2, "0")).join("");
const luma = (h) => {
  const [r, g, b] = hex(h).map((v) => {
    const x = v / 255;
    return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => {
  const [x, y] = [luma(a), luma(b)].sort((m, n) => n - m);
  return (x + 0.05) / (y + 0.05);
};
function fromLead() {
  const lead = IT(dayKey().lead);
  const pal = (lead.art && lead.art.palette) || ["#31423a", "#9c7538", "#efe9db"];
  const byDark = [...pal].sort((a, b) => luma(a) - luma(b));
  const stock = byDark[0];
  const mid = byDark[1] || byDark[0];
  const onStock = byDark[2] || "#efe9db";
  const accent = contrast(mid, "#f2eee4") >= 3.2 ? mid : mix(mid, "#000000", 0.55);
  return { stock, accent, paper: "#f2eee4", ink: "#1b221f", chalk: contrast(onStock, stock) >= 4.5 ? onStock : "#ffffff", soft: mix(accent, "#ffffff", 0.55) };
}
function setColour(key) {
  const c = key === "lead" ? fromLead() : COLOURS[key];
  const root = document.documentElement.style;
  for (const [k, v] of Object.entries(c)) root.setProperty("--" + (k === "soft" ? "accent-soft" : k), v);
  document.documentElement.dataset.colour = key;
  state.colour = key;
  document.querySelectorAll("[data-colour]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.colour === key)));
}

/* ---------- reader ---------- */
const stage = document.getElementById("stage");
const spread = document.getElementById("spread");
const counter = document.getElementById("counter");
const prevBtn = document.getElementById("prev");
const nextBtn = document.getElementById("next");
const reader = document.getElementById("reader");
const rsheet = document.getElementById("rsheet");
const rlabel = document.getElementById("rlabel");
let lastFocus = null;
let plan = {};

function render() {
  const pages = PAGES();
  const total = pages.length;
  state.twoUp = !state.printing && window.innerWidth >= 1100;
  const count = state.printing ? total : state.twoUp ? Math.min(2, total - state.index) : 1;
  plan = notePlan();
  let html = "";
  for (let i = 0; i < count; i++) html += pageHTML(pages[state.index + i], state.index + i + 1, plan);
  spread.innerHTML = html;
  counter.textContent = count === 2 ? `${state.index + 1}\u2013${state.index + 2} of ${total}` : `${state.index + 1} of ${total}`;
  spread.dataset.printing = String(!!state.printing);
  prevBtn.disabled = state.index === 0;
  nextBtn.disabled = state.index + count >= total;
  fit();
}
function fit() {
  if (state.printing) {
    spread.style.transform = "none";
    return;
  }
  const cols = state.twoUp ? 2 : 1;
  const w = stage.clientWidth - 32;
  const h = stage.clientHeight - 24;
  const s = Math.min(w / (cols * 794), h / 1123);
  spread.style.transform = `translate(-50%,-50%) scale(${s})`;
  spread.dataset.scale = s.toFixed(4);
}
function turn(step) {
  const total = PAGES().length;
  const count = state.twoUp ? Math.min(2, total - state.index) : 1;
  const next = Math.max(0, Math.min(state.index + step * count, total - 1));
  if (next === state.index) return;
  state.index = next;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return render();
  spread.classList.add("is-turning");
  window.setTimeout(() => {
    render();
    spread.classList.remove("is-turning");
  }, 130);
}
function setDay(key) {
  if (state.day === key) return;
  state.day = key;
  state.index = 0;
  document.querySelectorAll("[data-day]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.day === key)));
  if (state.colour === "lead") setColour("lead");
  render();
}
function openArticle(id) {
  const it = IT(id);
  if (!it.body) return;
  lastFocus = document.activeElement;
  rsheet.innerHTML = `<p class="label">${esc(window.DAYS.paper.name)}, ${esc(window.DAYS.paper.date)}</p>
    <h1 class="h1" style="margin-top:10px">${esc(it.title)}</h1>
    ${it.deck ? `<p class="deck" style="margin-top:12px">${esc(it.deck)}</p>` : ""}
    <p class="byline" style="margin-top:12px"><span>${esc(it.creator)}</span>${fav(it.creator)}<span>, ${esc(it.outlet)}, ${it.minutes} min</span></p>
    ${art(it)}
    <div class="body">${(it.body || []).map((b) => blockHTML(b, id, 0).replace(/ data-block="[^"]*"/, "")).join("")}</div>`;
  rlabel.textContent = `page ${featurePage(id)} of ${PAGES().length}`;
  reader.hidden = false;
  reader.scrollTop = 0;
  document.getElementById("back").focus();
}
function closeReader() {
  reader.hidden = true;
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
document.querySelectorAll("[data-day]").forEach((b) => b.addEventListener("click", () => setDay(b.dataset.day)));
document.querySelectorAll("[data-colour]").forEach((b) => b.addEventListener("click", () => setColour(b.dataset.colour)));
prevBtn.addEventListener("click", () => turn(-1));
nextBtn.addEventListener("click", () => turn(1));
document.getElementById("back").addEventListener("click", closeReader);
document.addEventListener("click", (e) => {
  const opener = e.target.closest("[data-open]");
  if (opener) openArticle(opener.dataset.open);
});
document.addEventListener("keydown", (e) => {
  if (!reader.hidden) {
    if (e.key === "Escape") closeReader();
    return;
  }
  if (e.key === "ArrowRight") turn(1);
  else if (e.key === "ArrowLeft") turn(-1);
});
let touchX = null;
stage.addEventListener("pointerdown", (e) => (touchX = e.clientX));
stage.addEventListener("pointerup", (e) => {
  if (touchX === null) return;
  const dx = e.clientX - touchX;
  touchX = null;
  if (Math.abs(dx) > 46) turn(dx < 0 ? 1 : -1);
});
window.addEventListener("resize", () => render());

/* the checks drive the pages through this */
window.__mock = {
  go: (key, index) => {
    state.day = key;
    document.querySelectorAll("[data-day]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.day === key)));
    state.index = index;
    render();
  },
  state,
  days: window.DAYS.days,
  printMode: (on) => {
    state.printing = !!on;
    state.index = 0;
    render();
  },
};
window.addEventListener("beforeprint", () => window.__mock.printMode(true));
window.addEventListener("afterprint", () => window.__mock.printMode(false));
setColour("house");
render();

/* =====================================================================
   What the checker would need from this file.
   check.mjs fixes its expectations in the file, and every one of them is
   about material.js: the 19 ids, the presets morning and weekend, a1's 19
   body blocks, and three facts about the Weekend pool. None of that is true
   of these five days. A rewrite of check.mjs that read this object would run
   the same checks with the right numbers:
     day:     the key of a day (used as go(day, i))
     ids:     every item id the edition must print exactly once
     features:how many features the day has
     whole:   {id, blocks} the full article that must print every block once, in order
     longest: {id, minutes} shortest: {id, minutes} counts: [read, watch, listen, soon]
   ===================================================================== */
window.CHECK_EXPECT = {
  days: [
    { day: "reading", ids: ["r1", "r2", "r3", "r4", "r5", "r6", "r7"], features: 5, whole: { id: "r1", blocks: 15 },
      longest: { id: "r7", minutes: 21 }, shortest: { id: "r5", minutes: 2 }, counts: [6, 1, 0, 0] },
    { day: "watching", ids: ["e1", "e2", "e3", "e4", "v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8", "a1"], features: 9, whole: { id: "a1", blocks: 3 },
      longest: { id: "v7", minutes: 34 }, shortest: { id: "v5", minutes: 7 }, counts: [1, 12, 0, 0] },
    { day: "quiet", ids: ["q1", "q2"], features: 2, whole: { id: "q1", blocks: 3 },
      longest: { id: "q2", minutes: 34 }, shortest: { id: "q1", minutes: 11 }, counts: [1, 0, 1, 0] },
    { day: "heavy", ids: ["h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8", "h9", "h10", "h11", "h12", "he1", "he2", "he3", "he4", "he5", "he6", "he7", "he8", "hv1", "hv2", "hv3", "hv4", "hv5", "hv6", "hv7", "hv8", "hv9", "hv10", "hm1", "hm2", "hm3", "hm4", "hm5", "hm6", "hm7", "hm8", "hm9", "hm10", "hu1", "hu2", "hu3", "hu4", "hu5"], features: 10, whole: { id: "h1", blocks: 14 },
      longest: { id: "hm8", minutes: 52 }, shortest: { id: "h12", minutes: 1 }, counts: [12, 18, 10, 5] },
    { day: "nopix", ids: ["n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8", "n9"], features: 7, whole: { id: "n1", blocks: 12 },
      longest: { id: "n9", minutes: 52 }, shortest: { id: "n3", minutes: 4 }, counts: [3, 4, 2, 0] },
  ],
};
