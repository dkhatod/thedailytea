// Shared fixture for the curated-edition mockups (TASK-DK0363).
// Every creator, title and text here is FICTIONAL. No picture exists: `art` describes a
// placeholder to draw (aspect, palette, kind). The `music` items are synthetic because the
// product has no music source yet. Mockups load this file with <script src> and must print
// its text unchanged.
window.MATERIAL = {
  paper: { name: "The Daily Tea", date: "Friday 13 November 2026", reader: "Dhruv" },

  // A favourite belongs to a creator, not to an item. Use this list for the mark.
  favourites: ["Mara Okonkwo", "Studio Kiln", "Slow Workshop"],

  // What the selector would return. A mockup does not compute this; it draws it.
  reasonText: {
    favourite: { says: "You marked {who} as a favourite.", control: "Favourites" },
    continuity: { says: "The next part of {series}, which you follow. The paper printed part {prev} on {prevDate}.", control: "Favourites" },
    rarity: { says: "{who} publishes about {every}. This is new.", control: "Lean" },
    freshness: { says: "Published {when}.", control: "Lean" },
    fit: { says: "It takes {minutes} minutes, and this sitting has room.", control: "Time" },
    preview: { says: "{minutes} minutes of unbroken text. This sitting prints the opening.", control: "Articles" },
  },

  presets: {
    morning: {
      label: "Morning tea", time: "short", lean: "catch up", articles: "preview", medium: "screen",
      statement: "Five minutes to read. Two features. 17 more besides.",
      lead: "a1", // the one feature that leads; `features` is the reading order
      extent: { read: 5, watch: 24, listen: 0 },
      features: [
        { id: "a1", mode: "preview", reasons: [["favourite", { who: "Mara Okonkwo" }], ["rarity", { who: "Mara Okonkwo", every: "once a month" }]] },
        { id: "e1", mode: "notice", reasons: [["continuity", { series: "Lantern Season", prev: 7, prevDate: "Friday 6 November" }]] },
      ],
      rundownFold: 2,
    },
    weekend: {
      label: "Weekend", time: "long", lean: "read", articles: "auto", medium: "screen",
      statement: "Thirty-one minutes to read. Eight features. 11 more besides.",
      lead: "a1", // the one feature that leads; `features` is the reading order
      extent: { read: 31, watch: 71, listen: 38 },
      // Order is the running order: fast, slow, fast.
      features: [
        { id: "e1", mode: "notice", reasons: [["continuity", { series: "Lantern Season", prev: 7, prevDate: "Friday 6 November" }]] },
        { id: "a3", mode: "full", reasons: [["freshness", { when: "this morning" }], ["fit", { minutes: 3 }]] },
        { id: "a1", mode: "full", reasons: [["favourite", { who: "Mara Okonkwo" }], ["fit", { minutes: 14 }]] },
        { id: "v1", mode: "notice", reasons: [["favourite", { who: "Slow Workshop" }]] },
        { id: "a2", mode: "preview", reasons: [["rarity", { who: "Field & Ledger", every: "every six weeks" }], ["preview", { minutes: 22 }]] },
        { id: "m1", mode: "notice", reasons: [["rarity", { who: "Ines Varga", every: "once a year" }]] },
        { id: "v2", mode: "notice", reasons: [["freshness", { when: "yesterday" }]] },
        { id: "e2", mode: "notice", reasons: [["continuity", { series: "Harbour Detectives", prev: 2, prevDate: "Sunday 8 November" }]] },
      ],
      rundownFold: 5,
    },
  },

  // Rundown groups, in order. Every item appears in exactly one group.
  groups: [
    { id: "read", label: "To read", items: ["a1", "a2", "a3", "a4", "a5", "a6", "a7"] },
    { id: "watch", label: "To watch", items: ["e1", "e2", "v1", "v2", "v3", "v4", "v5"] },
    { id: "listen", label: "To listen", items: ["m1", "m2", "m3"] },
    { id: "ahead", label: "Coming up", items: ["u1", "u2"] },
  ],

  items: {
    a1: {
      kind: "article", title: "The last hand-set newspaper in the valley", creator: "Mara Okonkwo", outlet: "Small Presses",
      deck: "A weekly paper still sets every line in metal. Its printer says the slowness is the product.",
      minutes: 14, favourite: true,
      art: { kind: "photograph", aspect: "3:2", palette: ["#2b2a28", "#b9a383", "#e9e2d3"], label: "the composing room" },
      body: [
        { p: "On Thursday nights the lights stay on at 14 Mill Row. Inside, Tobias Wren stands at a case of type that his grandfather bought second-hand, and sets the week's front page one letter at a time." },
        { p: "The paper has 900 subscribers. It has never had a website. Wren says he is asked about that every month, and every month he gives the same answer." },
        { quote: "People think I am protecting the past. I am protecting Thursday. If it were faster I would fill the time with more of it.", by: "Tobias Wren" },
        { h: "What slowness buys" },
        { p: "A hand-set page holds about 2,400 words. That limit decides everything upstream of it. The council report is four paragraphs because four paragraphs is what fits, and the reporter knows it before she sits down in the meeting." },
        { p: "Readers describe the result the same way: they finish it. Several told me they read every word, including the notices, and could not say that about anything else they subscribe to." },
        { h: "The arithmetic" },
        { p: "It does not make much money. Wren showed me the ledger: the paper cleared a little under a schoolteacher's salary last year, most of it from the job printing that shares the press." },
        { p: "He is training an apprentice, a nineteen-year-old who came to fix the roof and stayed. She sets the sports column now. It takes her three hours. It used to take her six." },
        { h: "A week in metal" },
        { p: "The week has a shape that nobody at the paper chose. Monday is for distribution: the used type goes back into its cases, letter by letter, which takes most of the day and which Wren calls the only honest way to proofread, because every mistake passes through your fingers a second time." },
        { p: "Tuesday and Wednesday belong to the inside pages. The notices come first, since they are paid for and cannot move. Then the council, the harbour board and the school. The columns are locked up as they are finished, and by Wednesday night three of the four pages cannot be changed without a mallet." },
        { p: "That leaves the front. It is kept open until Thursday afternoon on purpose. Whatever the town is talking about on Thursday goes there, at whatever length the remaining space allows. Twice last year that was six lines." },
        { quote: "A blank column on Thursday morning is the most valuable thing I own. I try very hard not to spend it early.", by: "Tobias Wren" },
        { h: "Who reads it" },
        { p: "I spent a Friday on the delivery round. The paper goes out by bicycle and by one van, and most of it is handed to a person. At the bakery it is read aloud, front page first, while the second batch proves. At the ferry office it is pinned up whole, and by noon somebody has always underlined something." },
        { p: "Nobody I met described it as news. They described it as the week. A retired pilot told me he keeps every issue from the year his wife was ill, because it is the only record he has of what happened outside the house." },
        { p: "A subscription costs less than a loaf a week. Wren has raised the price twice in eleven years, and both times he printed the arithmetic on the front page, in the open column." },
        { p: "When I left, the forme for page one was locked and waiting. The headline was eleven words long, and every one of them had been picked up by hand." },
      ],
    },
    a2: {
      kind: "article", title: "Notes on a year of counting birds badly", creator: "Field & Ledger", outlet: "Field & Ledger",
      deck: null, minutes: 22, favourite: false, art: null,
      body: [
        { p: "I started counting on the first of January with a notebook, a borrowed pair of binoculars and no method. This is an account of what that produced, which is mostly a record of my own mistakes, and a smaller record of birds." },
        { p: "The first mistake was to count at different times of day. For three months my numbers describe when I happened to be free, and almost nothing about the birds. A morning with forty sparrows and an evening with four are the same hedge." },
        { p: "The second mistake was to trust my ear. I logged a song thrush for six weeks before a neighbour, who has done this for thirty years, stood beside me and said it was a blackbird doing an impression. She was kind about it. She said everybody logs that thrush." },
        { p: "By April I had a rule: the same bench, the same twenty minutes after sunrise, and a mark only for a bird I had seen as well as heard. The totals fell by half. I think they also became true." },
        { p: "What surprised me is that the bad months are still useful. They are not data about birds. They are data about attention, and how long it takes a person to learn to look at one thing at a fixed time without wanting it to be more interesting than it is." },
        { p: "The rest of this note is the month-by-month table, the three species I am still unsure of, and what I will change next year." },
      ],
    },
    a3: {
      kind: "article", title: "The ferry adds a 6:10 sailing", creator: "Harbour Notes", outlet: "Harbour Notes",
      deck: "The early boat returns after two winters away.", minutes: 3, favourite: false,
      art: { kind: "photograph", aspect: "16:9", palette: ["#23405a", "#8fb0c4", "#f1efe8"], label: "the slipway at dawn" },
      body: [
        { p: "From Monday the first ferry leaves the east slip at 6:10, forty minutes earlier than now. The operator dropped the sailing in 2024 when the second boat went for repair." },
        { p: "The 6:10 connects with the first train inland. Season tickets cover it at no extra cost." },
        { p: "The last sailing of the day does not change." },
      ],
    },
    a4: { kind: "article", title: "A plain guide to sharpening a kitchen knife", creator: "Edge Case", outlet: "Edge Case", deck: "Two stones, ten minutes, and the one angle that matters.", minutes: 7, art: { kind: "photograph", aspect: "4:3", palette: ["#3a3a3a", "#c8c2b6", "#f4f1ea"], label: "a whetstone" } },
    a5: { kind: "article", title: "Open thread: what are you reading this week?", creator: "Small Presses", outlet: "Small Presses", deck: null, minutes: 1, art: null },
    a6: { kind: "article", title: "Why the town clock runs four minutes fast", creator: "Harbour Notes", outlet: "Harbour Notes", deck: "It is on purpose, and it dates from the railway.", minutes: 5, art: null },
    a7: { kind: "article", title: "Changelog: the map editor gets layers", creator: "Cartograph Dev Log", outlet: "Cartograph", deck: null, minutes: 4, art: { kind: "screenshot", aspect: "16:10", palette: ["#1d2330", "#5fd0a5", "#e8ecf2"], label: "the layers panel" } },

    e1: { kind: "episode", title: "The Night Market", series: "Lantern Season", episode: 8, of: 12, creator: "Studio Kiln", minutes: 24, favourite: true, when: "Out today", art: { kind: "key art", aspect: "2:3", palette: ["#1a1433", "#e8743b", "#f6d9a8"], label: "Lantern Season" } },
    e2: { kind: "episode", title: "Low Tide", series: "Harbour Detectives", episode: 3, of: 10, creator: "Pier Nine", minutes: 23, favourite: false, when: "Out today", art: { kind: "key art", aspect: "2:3", palette: ["#0f2b33", "#59b3a6", "#e6efe9"], label: "Harbour Detectives" } },
    v1: { kind: "video", title: "Building a writing desk from one board", creator: "Slow Workshop", minutes: 31, favourite: true, when: "Yesterday", art: { kind: "video still", aspect: "16:9", palette: ["#3b2a1c", "#c98f52", "#f2e6d4"], label: "a desk, half built" } },
    v2: { kind: "video", title: "Every bridge on the river, walked in a day", creator: "Long Way Round", minutes: 16, favourite: false, when: "Yesterday", art: { kind: "video still", aspect: "16:9", palette: ["#28343f", "#9fb3bf", "#eef1f2"], label: "a footbridge" } },
    v3: { kind: "video", title: "Sharpening stream (live replay)", creator: "Edge Case", minutes: 122, favourite: false, when: "Wednesday", art: null },
    v4: { kind: "video", title: "Devlog 41: layers, at last", creator: "Cartograph Dev Log", minutes: 9, favourite: false, when: "Yesterday", art: { kind: "video still", aspect: "16:9", palette: ["#1d2330", "#5fd0a5", "#e8ecf2"], label: "a map with layers" } },
    v5: { kind: "video", title: "Three knots worth knowing", creator: "Long Way Round", minutes: 6, favourite: false, when: "Tuesday", art: { kind: "video still", aspect: "16:9", palette: ["#2e3a2c", "#b8c29a", "#f1f2e8"], label: "rope on a cleat" } },

    m1: { kind: "album", synthetic: true, title: "Salt Year", creator: "Ines Varga", minutes: 38, tracks: ["Slipway", "Salt Year", "The 6:10", "Small Hours", "Ledger", "Thursday", "Low Tide", "Mill Row", "Home Light"], when: "Out today", art: { kind: "sleeve", aspect: "1:1", palette: ["#d9d2c4", "#c4452d", "#1c1c1c"], label: "Salt Year" } },
    m2: { kind: "track", synthetic: true, title: "Paper Boats (single)", creator: "The Quiet Engine", minutes: 4, when: "Out today", art: { kind: "sleeve", aspect: "1:1", palette: ["#f0c75e", "#2a4d69", "#fdf6e3"], label: "Paper Boats" } },
    m3: { kind: "podcast", synthetic: true, title: "Episode 112: the people who repair clocks", creator: "Workbench Radio", minutes: 47, when: "Thursday", art: null },

    u1: { kind: "upcoming", title: "Lantern Season, episode 9", creator: "Studio Kiln", when: "Friday 20 November", art: null },
    u2: { kind: "upcoming", title: "Harbour Detectives, episode 4", creator: "Pier Nine", when: "Sunday 15 November", art: null },
  },
};
