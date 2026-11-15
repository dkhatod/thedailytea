// The specimen book, lane A: material and page renderers (TASK-DK0363, plan step 0a).
// Every template of page kit §7.1 is drawn here as its own pages, each with a hard case.
// Every creator, title, track and body in this file is FICTIONAL. No picture exists: `art`
// describes a placeholder to draw (aspect, palette, kind). The page prints this text
// unchanged and adds only the labels of page kit §4.
//
// The book is not an edition: it is one drawing per page, numbered 1 to N. A page number
// that a cover or a contents prints is the page of this book that draws that item's feature.
window.SPECIMENS = {
  paper: { name: "The Daily Tea", date: "Saturday 14 November 2026", reader: "Dhruv" },

  // The favourite belongs to a creator. The mark prints wherever the name prints.
  favourites: ["Léa Nakagawa", "Studio Kōhaku", "Ondine Fabre"],

  // The product's reason sentences, unchanged from material.js: the codes are the contract.
  reasonText: {
    favourite: { says: "You marked {who} as a favourite.", control: "Favourites" },
    continuity: { says: "The next part of {series}, which you follow. The paper printed part {prev} on {prevDate}.", control: "Favourites" },
    rarity: { says: "{who} publishes about {every}. This is new.", control: "Lean" },
    freshness: { says: "Published {when}.", control: "Lean" },
    fit: { says: "It takes {minutes} minutes, and this sitting has room.", control: "Time" },
    preview: { says: "{minutes} minutes of unbroken text. This sitting prints the opening.", control: "Articles" },
  },

  // Rundown groups, in order. Every item appears in exactly one group.
  groups: [
    { id: "read", label: "To read", items: ["al", "aw", "ah", "ap", "aq", "ao", "as", "at", "ay", "b1", "b2", "b3", "b4", "r1", "r2", "r3", "r4", "r5", "r6"] },
    { id: "watch", label: "To watch", items: ["ej", "e1", "e2", "e3", "en", "v1", "v2", "v3", "v4", "v5", "r7", "r8"] },
    { id: "listen", label: "To listen", items: ["m1", "m2", "m3", "s1", "p1", "r9", "r10"] },
    { id: "ahead", label: "Coming up", items: ["u1", "u2", "r11", "r12", "r13", "r14"] },
  ],

  items: {
    // ---- articles: the feature bodies ----
    al: {
      kind: "article",
      title: "The town that moved its clock four minutes fast so that nobody misses the boat, and now argues about it every single week",
      creator: "Léa Nakagawa", outlet: "The Long Shore",
      deck: "The ferry leaves at ten past. The clock has said ten past since 2019. Only one of those two facts is official.",
      minutes: 11, favourite: true,
      art: { kind: "photograph", aspect: "3:2", palette: ["#2f3a3d", "#a9b6ac", "#eee9dd"], label: "the harbour clock" },
      body: [
        { p: "The clock above the harbour office runs four minutes fast. It has done so for six years, and the reason is written on a card inside the door of the mechanism: the last ferry leaves at ten past the hour, and the walk from the top of the town takes eleven minutes." },
        { p: "Nobody in the town agrees on whether this is a good arrangement. What everybody agrees on is that you can set your watch by the argument, which starts in the café at about half past eight and ends when the first boat goes out." },
        { quote: "A clock that lies is a clock you have to think about. I would rather think about the boat than about the clock.", by: "Ruth Alderman, harbour office" },
        { h: "How four minutes were chosen" },
        { p: "Four minutes is the length of the walk from the council steps to the slipway at a pace a person can hold with a bag. It was measured, twice, by two different people, on a wet Tuesday. The second measurement was a minute longer and was discarded, which is the part of the story that the town enjoys most." },
        { p: "The railway timetable, the school bell and the church all keep official time. So the town runs on two clocks, four minutes apart, and has developed a way of saying which one it means. A meeting called for nine is at nine. A boat called for ten past is at four minutes past, which the clock calls ten past." },
        { p: "The arrangement works because the ferry is the only thing anyone is ever late for. Nobody has missed it since 2019. Two people have missed a wedding." },
        { art: { kind: "photograph", aspect: "3:2", palette: ["#3b3a33", "#b9a583", "#efe8d8"], label: "the card inside the door" } },
        { h: "The objection" },
        { p: "The objection is not really about four minutes. It is about a public instrument being wrong on purpose, in a way that a visitor cannot know. The council has been asked three times to put a second hand on the office wall that keeps official time, and three times has decided the card in the door is enough." },
        { quote: "If you tell a stranger the clock is fast, he trusts you. If you tell him nothing, he trusts the clock. I know which of those I would rather be.", by: "Bram Ostrowski, retired signalman" },
        { h: "The winter it stopped" },
        { p: "In October the mechanism stopped for a day and a half. The harbour office put a printed notice on the door and a plastic clock in the window, and for thirty-six hours the town ran on official time. Two people missed the boat. Both of them said the same thing at the same time, which nobody wrote down and everybody repeats: it was the clock's fault." },
        { p: "The mechanism is wound by hand twice a week, on Mondays and Thursdays, by whoever is in the office and can reach the door. The card says Monday and Thursday. It has said so since 2019, and nobody has ever checked whether the days matter, because a clock wound twice a week does not care which two days." },
        { p: "What the card does not say is that the four minutes were chosen by a committee of five, of whom two are dead and one has left the town. The minutes of that meeting are in the harbour office, in a folder, and are the only record of an argument that the town now has about twice a month without knowing it has already been had." },
        { p: "The clockmaker who will repair the mechanism in the spring has asked that the card be photographed before it comes out, in case the writing fades. The harbour office has done this. The photograph is on the wall next to the clock, at eye height, and two people have asked what it is, and both of them were visitors." },
        { p: "The clock is being repaired in the spring. The card will go back inside the door, and the argument will go back to the café, and the ferry will go on leaving at four minutes past, which the clock calls ten past." },
      ],
    },

    // The wall: twelve paragraphs, no heading, no quote, no deck, no picture.
    aw: {
      kind: "article", title: "Night Shift", creator: "Oisín Kerrigan", outlet: "The Long Shore",
      deck: null, minutes: 16, favourite: false, art: null,
      body: [
        { p: "The bakery on Quay Street starts at eleven at night, which is earlier than the bakers would like and later than the ovens would like, and the difference between those two is the whole of the job." },
        { p: "The first hour is the dough that was mixed at six the evening before. It has been in the cold room since then, and it comes out heavy and slack and smells of beer. It is divided by hand into pieces that weigh the same, which the baker checks on a scale that has been on the same shelf for thirty years." },
        { p: "The second hour is shaping. This is the part that cannot be taught in a week. A piece of dough is rounded, rested, and then pulled into a shape that will hold its own weight in an oven that is trying to flatten it. The baker does not look at her hands while she does it." },
        { p: "At one the ovens are at temperature. The shop is warm enough to sit in and too warm to sleep in, and the two night bakers have arranged their lives around that fact in ways they do not describe as arrangements." },
        { p: "One of them walks in from the far side of town, forty minutes, in all weather, because the first bus is at half past five and by then the bread is out of the oven and the day has started without her." },
        { p: "The other lives above the shop and has done for eleven years. She says she stopped hearing the mixer in the second year. She says she wakes up if it stops, which has happened twice, both times because of the fuse." },
        { p: "Between two and four nothing much is decided. The bread is in the oven or it is cooling, and the work is waiting, and the waiting is done standing up with a radio on at a volume that would be considered antisocial at any other hour." },
        { p: "At four the first delivery goes out. The driver has a route that has not changed since the new estate was built, and the new estate is not on it, because the driver has decided that the new estate can wait until the light is better." },
        { p: "At half past four the shutter goes up. The first customer is usually a man in a boat coat who buys the same loaf and says the same sentence about the weather, and the sentence is not the point, and both of them know it is not the point." },
        { p: "By five there is a queue. It is a short queue and it moves because the person at the front has already decided. Nobody in it has been awake for two hours except the two people serving, who have been awake for six." },
        { p: "At six the night bakers go home. One of them sleeps until two in the afternoon, which she says is the price, and the other does not sleep at all until the evening, which she says is the other price." },
        { p: "The shop closes at four. By then the bread that is left is in a basket at half price, and the two of them are somewhere else, asleep or awake, having handed the day to people who will never see the room they work in at eleven at night." },
      ],
    },

    // A heading every second paragraph.
    ah: {
      kind: "article", title: "The repair café that will not throw a kettle away",
      creator: "Zoë Marchetti", outlet: "Workbench Weekly",
      deck: "Once a month, eleven volunteers and a room full of broken things.",
      minutes: 9, favourite: false,
      art: null,
      body: [
        { p: "The hall opens at nine and by ten past nine there are fourteen people in the queue, most of them holding something with a plug on it. The repair café has been running on the first Saturday of the month for four years, and it has never once run out of work." },
        { h: "What people bring" },
        { p: "Kettles, lamps, radios, a sewing machine from 1962, three e-scooters that nobody will admit to owning, and a great many things that need one new part and cost less to replace than to mend. That last category is the whole argument in a sentence." },
        { h: "Why the volunteers do it" },
        { p: "None of the eleven is paid. Two are retired electricians, one repairs instruments, one is a fifteen-year-old who came with her father and now runs the soldering table. They describe the work as the same work they would do anyway, with better company." },
        { h: "The table rule" },
        { p: "The rule at the soldering table is that the owner stays and watches. This is presented as a safety requirement and is really a teaching method. People who watch a thing being mended bring it back the next time, and the next time they bring a friend with a lamp." },
        { h: "The numbers" },
        { p: "Last year the café weighed what it kept out of the bin: 1.4 tonnes. It also counted the things it could not mend, which came to just under a third, and it tells people that number at the door so that nobody arrives expecting a miracle." },
        { p: "The hall costs nothing because the council owns it. The parts come out of a tin. The tin is short about once a year, and when it is short, somebody puts a note on the tea table and the tin is not short by the end of the morning." },
        { h: "The last hour" },
        { p: "By half past twelve the queue is gone and the tables are being wiped. There is a moment, most months, when somebody's radio comes back to life on the third attempt and the whole room stops what it is doing to listen to it, and then goes back to wiping tables." },
        { p: "The next one is on the seventh. Bring the kettle. Bring the part if you know what it is, and if you do not, bring the kettle." },
      ],
    },

    // The 3:1 panorama; one reason.
    ap: {
      kind: "article", title: "Eleven bridges in one afternoon",
      creator: "Jules Pemberton", outlet: "The Long Shore",
      deck: null, minutes: 8, favourite: false,
      art: { kind: "photograph", aspect: "3:1", palette: ["#2b3a44", "#9db4bd", "#eef1ef"], label: "the river from the third bridge" },
      body: [
        { p: "There are eleven bridges over the lower river and I walked over all of them between one and six, which is not a feat and is more walking than it sounds, because two of them are a mile apart and one of them you are not allowed to stop on." },
        { p: "The bridges are not a set. Four are old enough to be listed, three are concrete and were built to replace bridges that had been swept away, two carry pipes rather than people, one is a footbridge that was paid for by a lottery grant, and one is a mistake that is now a viewpoint." },
        { quote: "You can date any photograph of this river by which bridge is missing from it.", by: "The notice on the fifth bridge" },
        { p: "The mistake is the tenth. It was built to carry a road that was never built, so it stands in a field, four metres above dry grass, with a good view of a distributor road and no way onto it. People walk out to it on Sundays. Somebody has painted the railings, twice, in different colours." },
        { p: "I finished at the eleventh at twenty past five, which is the hour when the water goes the colour of the sky and every bridge looks like the right bridge to have built." },
      ],
    },

    // A 119-character title and no picture: the type form of a cover and of an opener.
    at: {
      kind: "article",
      title: "The boathouse that three generations of one family have repaired, and the argument about whether the roof or the boat comes first",
      creator: "Perpetua Chase", outlet: "Harbour Notes",
      deck: "The lease runs out in March. The family has asked for forty years and got five.",
      minutes: 13, favourite: false, art: null,
      body: [
        { p: "The boathouse is 31 metres long and holds one boat, which is not the boat the family built it for. The first boat went in 1978, the second in 1994, and the third is under a tarpaulin in the middle of the floor, where it has been since the roof started leaking in 2019." },
        { p: "The argument about whether the roof or the boat comes first has been going on for five years and has a shape that everyone in the family can recite. The roof protects the boat. The boat is what the roof is for. Neither will be finished in the time the lease allows." },
        { quote: "We are not asking for the building. We are asking for the lease to outlast the roof. That is the whole request, and it takes eleven words.", by: "Marta Alderman, the third generation" },
        { h: "What the lease says" },
        { p: "The lease is for forty years and was granted in 1985. It has five years left. The harbour authority has offered a new lease of five years, which the family says is the length of a repair and not of a building." },
        { p: "The authority's position is that the land may be needed. The family's position is that the land has been needed since 1985 and has never once been asked for. Both positions are on file, in the same folder, forty pages apart." },
      ],
    },

    // Two words, a 2:3 picture, and a body with a heading every second paragraph.
    ay: {
      kind: "article", title: "The Boathouse", creator: "Nell Adjei", outlet: "The Long Shore",
      deck: null, minutes: 10, favourite: false,
      art: { kind: "photograph", aspect: "2:3", palette: ["#243038", "#94a6ad", "#efeee6"], label: "the boathouse door" },
      body: [
        { p: "The door is the oldest part of the building and the only part that has never been replaced. It is wide enough for a boat to come in sideways and low enough that everybody who uses it has, at some point, hit their head on it." },
        { p: "Inside, the floor slopes towards a drain that was put in by the second owner and has never once been blocked, which the third owner mentions every time the subject of drains comes up." },
        { h: "The slip" },
        { p: "The slip is original. It goes out nine metres and is usable for about four hours of the tide, which is enough for one launch and one recovery if nobody is in a hurry, and not enough if anybody is." },
        { p: "The rails were replaced in 1994 and the replacements are worse than the originals, which is a sentence the family says often and which nobody has ever acted on, because acting on it means closing the slip for a summer." },
        { h: "The tarpaulin" },
        { p: "The tarpaulin over the third boat is replaced every two years. It is the only maintenance the family has kept up without argument, on the grounds that a tarpaulin is cheaper than a boat and cheaper than a decision." },
        { p: "Under it, the boat is about four fifths finished. The remaining fifth is the deck, which needs the roof, which needs the lease, which needs a decision that has now been five years in the shape of an argument." },
        { h: "The door" },
        { p: "The door still shuts. It is the only part of the building that does exactly what it was made to do, and the family has decided, without ever saying so out loud, to leave it alone." },
      ],
    },

    // A 1:1 picture; a heading and a quote.
    aq: {
      kind: "article", title: "Ninety days of one photograph a day",
      creator: "Ana Belén Ríos", outlet: "Field & Frame",
      deck: "The rule was one frame, before breakfast, no second attempt.",
      minutes: 7, favourite: false,
      art: { kind: "photograph", aspect: "1:1", palette: ["#40352d", "#cbb99a", "#f5f0e6"], label: "the same window, day forty" },
      body: [
        { p: "The rule was one frame, before breakfast, no second attempt, from the same window. The window faces a yard with a wall, a drain and, for most of the ninety days, a bicycle that belongs to somebody in the flat above." },
        { p: "For the first two weeks the photographs are about the light. For the next two they are about the bicycle, which moves, and then about the wall, which is repointed in June, and after that they are about the weather, which is the only one of these things that a person cannot arrange." },
        { h: "What the constraint did" },
        { p: "The constraint removed the two decisions that usually stop me: where to stand, and when to press. With those gone, the only thing left to look at was the difference between one morning and the next, and that turned out to be more than I had expected and less than I hoped." },
        { quote: "A photograph a day is not a diary. A diary would have said what happened. This only says what it looked like from one place.", by: "Ana Belén Ríos" },
        { p: "On day sixty-one I forgot until the evening and the series has a hole in it, which I have kept, because a constraint that is never broken is a description of a habit and not of a week." },
        { p: "The ninety prints are pinned in order on a wall in the same room. From three metres away they read as one grey rectangle that gets greener. From half a metre they are ninety separate mornings, and the bicycle is in fifty-one of them." },
      ],
    },

    // A 2:3 picture; six paragraphs.
    ao: {
      kind: "article", title: "The last lamplighter on the coast road",
      creator: "Nell Adjei", outlet: "Harbour Notes",
      deck: "Thirty-two lamps, one van, and a route that has not changed since the lamps were gas.",
      minutes: 12, favourite: false,
      art: { kind: "photograph", aspect: "2:3", palette: ["#1e2a30", "#8fa3a8", "#f0ece2"], label: "a lamp on the coast road" },
      body: [
        { p: "The van goes out at dusk. Thirty-two lamps stand along eleven kilometres of coast road, and each one is checked by a person who gets out, looks up, and writes a mark in a book that has a page for every lamp." },
        { p: "The lamps have not been gas since 1974. The route has not changed since the lamps were gas, which means the van stops twice at places where there is no lamp any more, and the driver stops anyway, and looks up, and writes the mark." },
        { p: "He took the round over from his mother, who took it over from a man whose name he knows only from the front of the book. The book goes back to 1968. Some of the marks in it are ticks. Some are a word. One, in 1983, is a drawing of a bird." },
        { p: "The lamps are being replaced in stages with fittings that report their own faults. The council says the van will keep going out, because the report is not the same as the look. The driver says he has heard that sentence before, about other vans." },
        { p: "What he looks for is not a fault. A fault reports itself. He looks for the lamp that is on and should not be, or off and lit by something else, or leaning, or has a nest in the top of it, and he looks at the sea, which is the only part of the round that changes." },
        { p: "The round takes seventy minutes in summer and two hours in January. He does it in both, and the book fills at the same rate, and the last page of it is blank for about a month, which he says is the best part of the job." },
      ],
    },

    // A whole short article.
    as: {
      kind: "article", title: "Low Water", creator: "Hollis Vane", outlet: "Harbour Notes",
      deck: "For two hours the causeway is a road. Then it is a reef.",
      minutes: 3, favourite: false,
      art: { kind: "photograph", aspect: "4:3", palette: ["#23343a", "#94a9ac", "#efece1"], label: "the causeway at low water" },
      body: [
        { p: "The causeway opens for two hours either side of low water. The times are printed on a board at each end and are wrong by up to twenty minutes, which the board admits in small letters at the bottom." },
        { p: "People cross for the island, which has a chapel, a house and a sheep. The sheep is not always the same sheep and nobody has ever explained this." },
        { p: "The sign that says the causeway is closed is on a chain and has been reversed by the tide so many times that the paint is on both sides, and it is not clear which side is the warning." },
      ],
    },

    // ---- previews and briefs ----
    b1: {
      kind: "article", title: "What the tide took, and what the council put back",
      creator: "Perpetua Chase", outlet: "Harbour Notes",
      deck: "A seawall, a car park, and eleven months of arguments about both.",
      minutes: 18, favourite: false,
      art: { kind: "photograph", aspect: "16:9", palette: ["#26343c", "#93aab2", "#eef0ec"], label: "the sea wall in February" },
      body: [
        { p: "The sea took forty metres of the car park in February and the council has spent eleven months deciding what to put back. The answer, agreed in October, is not a car park." },
        { p: "What goes there instead is a wall of rock, a path, and a strip of salt marsh that will be underwater twice a month and will hold the next wave better than anything built. It is the cheapest of the four options and the only one that gets harder to argue with every year." },
      ],
    },
    b2: {
      kind: "article", title: "A short history of the town's second name",
      creator: "Fen & Feather", outlet: "Fen & Feather",
      deck: null, minutes: 9, favourite: false, art: null,
      body: [
        { p: "The town has two names and has had both since before the first map. The one on the sign is the one the post office uses. The other one is the one people use when they are talking about home, and it is not written down anywhere official." },
        { p: "It appears in a court record of 1604, in a letter of 1801, and in the title of a song that everybody in the town can sing the first line of. Nobody can say which name came first." },
      ],
    },
    b3: {
      kind: "article", title: "The bus that waits for one passenger", creator: "Oisín Kerrigan", outlet: "The Long Shore",
      deck: "It is not in the timetable. It has run every Thursday for nine years.",
      minutes: 6, favourite: false,
      art: { kind: "photograph", aspect: "3:2", palette: ["#33302a", "#b9a583", "#f1ece0"], label: "the bus at the top of the hill" },
      body: [
        { p: "The 4.40 from the square is not in the timetable. It leaves at 4.44, waits at the top of the hill for four minutes, and goes on to the estate because the driver's mother lives there and the bus goes past her door anyway." },
      ],
    },
    b4: {
      kind: "article", title: "Why the library's loudest room is the quiet one",
      creator: "Zoë Marchetti", outlet: "Workbench Weekly",
      deck: "The children's corner, at four in the afternoon.",
      minutes: 5, favourite: false, art: null,
      body: [
        { p: "At four in the afternoon the children's corner of the library is the loudest room in the building, and it is the room that people come to in order to be quiet. Both of these are true and the librarians have decided not to resolve them." },
        { p: "What they did instead was move the desks. The adults now sit where they can see the corner, and the corner now has a rug, and the volume in the whole building has gone down by a measurable amount, which one of the librarians has measured." },
      ],
    },

    // ---- episodes: key art at 2:3 ----
    ej: {
      kind: "episode", series: "霧の港", title: "灯台守の長い夜", episode: 8, of: 12,
      creator: "Studio Kōhaku", minutes: 24, favourite: true, when: "Out today",
      art: { kind: "key art", aspect: "2:3", palette: ["#161033", "#e07a3a", "#f7dcaa"], label: "霧の港" },
    },
    e1: {
      kind: "episode", series: "Rookery", title: "The Second Key", episode: 3, of: 9,
      creator: "Rookery Studio", minutes: 41, favourite: false, when: "Out today",
      art: { kind: "key art", aspect: "2:3", palette: ["#101d22", "#6fa5a0", "#e9f0ec"], label: "Rookery" },
    },
    e2: {
      kind: "episode", series: "The Salt Road", title: "Everything the Water Left", episode: 12, of: 12,
      creator: "Rookery Studio", minutes: 55, favourite: false, when: "Yesterday",
      art: { kind: "key art", aspect: "2:3", palette: ["#2a1a1a", "#c2703f", "#f4dcc4"], label: "The Salt Road" },
    },
    e3: {
      kind: "episode", series: "Harbour Light", title: "Pilot", episode: 1, of: 3,
      creator: "Pier & Pine", minutes: 28, favourite: false, when: "Yesterday",
      art: { kind: "key art", aspect: "2:3", palette: ["#17242c", "#5f93a8", "#e7eeee"], label: "Harbour Light" },
    },
    en: {
      kind: "episode", series: "Tidewater", title: "The Long Room", episode: 5, of: 7,
      creator: "Tidewater Radio", minutes: 33, favourite: false, when: "Wednesday",
      art: null,
    },

    // ---- videos: a still at 16:9 ----
    v1: {
      kind: "video", title: "Making a stool from a single plank", creator: "Ondine Fabre",
      minutes: 27, favourite: true, when: "Yesterday",
      art: { kind: "video still", aspect: "16:9", palette: ["#3a2b1d", "#c68f52", "#f3e7d5"], label: "a stool, half made" },
    },
    v2: {
      kind: "video", title: "Every lamp on the coast road, filmed at dusk", creator: "Ondine Fabre",
      minutes: 14, favourite: true, when: "Yesterday",
      art: { kind: "video still", aspect: "16:9", palette: ["#1d2a33", "#8ba3ae", "#eef1f1"], label: "the eleventh lamp" },
    },
    v3: {
      kind: "video", title: "Repairing a 1962 sewing machine (full session)", creator: "Zoë Marchetti",
      minutes: 96, favourite: false, when: "Wednesday",
      art: { kind: "video still", aspect: "16:9", palette: ["#2c2c2c", "#b9b2a4", "#f2efe8"], label: "the bobbin case" },
    },
    v4: {
      kind: "video", title: "Three knots for a boat you do not own", creator: "Hollis Vane",
      minutes: 8, favourite: false, when: "Tuesday",
      art: { kind: "video still", aspect: "16:9", palette: ["#2b3a2c", "#a8b894", "#f0f1e6"], label: "rope on a cleat" },
    },
    v5: {
      kind: "video", title: "The causeway crossing, in real time", creator: "Hollis Vane",
      minutes: 4, favourite: false, when: "Monday",
      art: null,
    },

    // ---- albums and other audio ----
    m1: {
      kind: "album", synthetic: true, title: "Harbour Sessions", creator: "Mackerel Sky",
      minutes: 21, favourite: false, when: "Out today",
      art: { kind: "sleeve", aspect: "1:1", palette: ["#cdd6d2", "#2f5a5d", "#1a1a1a"], label: "Harbour Sessions" },
      tracks: ["Slack Water", "The 4.44", "Harbour Sessions"],
    },
    m2: {
      kind: "album", synthetic: true, title: "Eleven Bridges", creator: "Vesna Ilić",
      minutes: 68, favourite: false, when: "Out today",
      art: { kind: "sleeve", aspect: "1:1", palette: ["#d6cfc0", "#a03a2a", "#1d1d1d"], label: "Eleven Bridges" },
      tracks: ["First Bridge", "Pipe Bridge", "The Mistake", "Third Bridge", "Slack Water", "Mistake, Repainted",
        "Footbridge", "The Long One", "Concrete, 1961", "Concrete, 1963", "Under the Tenth", "Eleventh",
        "Wet Grass", "Two Colours", "The Viewpoint", "Nobody Stops", "Half a Mile", "Distribution Road",
        "Four Metres", "Sunday Walk", "The Water Goes Grey", "Eleven Bridges"],
    },
    m3: {
      kind: "album", synthetic: true, title: "Quay Street", creator: "Mackerel Sky",
      minutes: 19, favourite: false, when: "Thursday",
      art: null,
      tracks: ["Eleven at Night", "Cold Room", "Scale", "Second Hour", "Shutter"],
    },
    s1: {
      kind: "track", synthetic: true, title: "Tape Hiss (single)", creator: "Vesna Ilić",
      minutes: 4, favourite: false, when: "Out today",
      art: { kind: "sleeve", aspect: "1:1", palette: ["#efd27a", "#2b4a63", "#fdf7e6"], label: "Tape Hiss" },
    },
    p1: {
      kind: "podcast", synthetic: true, title: "Episode 41: the people who mend kettles", creator: "Workbench Weekly",
      minutes: 52, favourite: false, when: "Thursday", art: null,
    },

    // ---- coming up ----
    u1: { kind: "upcoming", title: "霧の港, episode 9", creator: "Studio Kōhaku", when: "Friday 20 November", art: null },
    u2: { kind: "upcoming", title: "The Salt Road: a second series", creator: "Rookery Studio", when: "Sunday 22 November", art: null },

    // ---- the back of the book: items that only ever print as a rundown line ----
    r1: { kind: "article", title: "The tide tables are printed a year ahead", creator: "Harbour Notes", minutes: 4, art: null },
    r2: { kind: "article", title: "A bench, a plaque, and no explanation", creator: "Nell Adjei", minutes: 3, art: null },
    r3: { kind: "article", title: "Notes on repointing a wall in June", creator: "Ana Belén Ríos", minutes: 6, art: null },
    r4: { kind: "article", title: "The school's second bell is nine seconds late", creator: "Oisín Kerrigan", minutes: 2, art: null },
    r5: { kind: "article", title: "What the harbour office keeps in the drawer", creator: "Perpetua Chase", minutes: 7, art: null },
    r6: { kind: "article", title: "Two colours of paint on one railing", creator: "Fen & Feather", minutes: 2, art: null },
    r7: { kind: "video", title: "A walk around the new estate, before the light", creator: "Ondine Fabre", minutes: 19, when: "Tuesday", art: null },
    r8: { kind: "video", title: "The mixer stops: forty seconds of quiet", creator: "Workbench Weekly", minutes: 1, when: "Monday", art: null },
    r9: { kind: "track", synthetic: true, title: "Nine Seconds (single)", creator: "Mackerel Sky", minutes: 3, when: "Out today", art: null },
    r10: { kind: "podcast", synthetic: true, title: "Episode 12: a book of marks, 1968 to now", creator: "Tidewater Radio", minutes: 38, when: "Wednesday", art: null },
    r11: { kind: "upcoming", title: "Rookery, episode 4", creator: "Rookery Studio", when: "Friday 20 November", art: null },
    r12: { kind: "upcoming", title: "Harbour Sessions, on tape", creator: "Mackerel Sky", when: "Saturday 28 November", art: null },
    r13: { kind: "upcoming", title: "The repair café, seventh of the month", creator: "Workbench Weekly", when: "Saturday 7 November", art: null },
    r14: { kind: "upcoming", title: "Eleven Bridges, a listening walk", creator: "Vesna Ilić", when: "Sunday 29 November", art: null },
  },
};

const S = window.SPECIMENS;
const ITEMS = S.items;
const PAPER = S.paper;
const BOOK_NAME = "Specimen book";

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fav = (name) => (S.favourites.includes(name) ? '<span class="fav" data-mark aria-label="favourite">&#10022;</span>' : "");
const sample = (it) => (it.synthetic ? '<span class="sample" data-mark>sample</span>' : "");
const SET_BY = { Favourites: "your favourites", Lean: "catch up or read", Time: "your sitting", Articles: "preview or full" };

function lengths(it) {
  if (it.kind === "upcoming") return it.when;
  if (it.kind === "album" || it.kind === "track" || it.kind === "podcast") return `${it.minutes} min to listen`;
  if (it.kind === "episode" || it.kind === "video") return `${it.minutes} min to watch`;
  return `${it.minutes} min read`;
}
function credit(it, tail) {
  // one text run: a creator and an outlet are one line, not two boxes eight pixels apart
  const out = it.outlet && it.outlet !== it.creator ? `, ${esc(it.outlet)}` : "";
  return `<span>${esc(it.creator)}${fav(it.creator)}${out}${tail ? esc(tail) : ""}</span>`;
}
function artFigure(a, style) {
  if (!a) return "";
  const [w, h] = a.aspect.split(":");
  const kind = a.kind.replace(/\s+/g, "");
  return `<figure class="art art--${kind}" style="--a:${w} / ${h};--c1:${a.palette[0]};--c2:${a.palette[1]};--c3:${a.palette[2]};${style || ""}">
      <figcaption><span>${esc(a.label)}</span><span>${esc(a.kind)}</span></figcaption>
    </figure>`;
}
const art = (it, style) => artFigure(it.art, style);
function titleInline(id) {
  const it = ITEMS[id];
  return it.body ? `<button type="button" class="open" data-open="${id}">${esc(it.title)}</button>` : `<span>${esc(it.title)}</span>`;
}
function titleOf(id, cls) {
  return `<h2 class="${cls}">${titleInline(id)}</h2>`;
}

/* ---------- body blocks ---------- */
function blockHTML(b, id, i, span) {
  const mark = ` data-block="${id}:${i}"`;
  if (b.p) return `<p${mark}>${esc(b.p)}</p>`;
  if (b.h) return `<h3${mark}>${esc(b.h)}</h3>`;
  if (b.quote) return `<blockquote${mark}${span ? ' class="span-all"' : ""}><p>${esc(b.quote)}</p><footer>${esc(b.by)}</footer></blockquote>`;
  if (b.art) return `<div${mark} class="body-art">${artFigure(b.art)}</div>`;
  return "";
}
function bodyHTML(id, from, to, cls, spanQuote) {
  const body = ITEMS[id].body || [];
  const parts = [];
  for (let i = from; i <= to; i++) if (body[i]) parts.push(blockHTML(body[i], id, i, spanQuote && !spanQuote.done && body[i].quote && (spanQuote.done = true)));
  return `<div class="${cls || "cols"}">${parts.join("")}</div>`;
}
function bodyFrom(id, from, cls) {
  return bodyHTML(id, from, (ITEMS[id].body || []).length - 1, cls);
}

/* ---------- margin notes ---------- */
function noteHTML(x) {
  return `<aside class="note" data-note-for="${x.id}">
        <span class="n">${x.n}</span>
        <span><span class="says" data-note-says>${esc(x.says)}</span><span class="setby">Set by: ${esc(x.setby)}</span></span>
      </aside>`;
}
const notesHTML = (notes) => (notes || []).map(noteHTML).join("");

/* ---------- three counted facts about the whole pool ---------- */
function numbersPanel() {
  const timed = Object.entries(ITEMS).filter(([, it]) => it.minutes);
  const longest = timed.reduce((a, b) => (b[1].minutes > a[1].minutes ? b : a));
  const shortest = timed.reduce((a, b) => (b[1].minutes < a[1].minutes ? b : a));
  const counts = S.groups.map((g) => `${g.items.length} ${g.label.toLowerCase()}`);
  const row = (fact, label, value) =>
    `<p class="nrow" data-fact="${fact}"><span class="nl">${esc(label)}</span><span class="nt">${value}</span></p>`;
  return `<section class="numbers">
      <h3 class="plabel">The numbers</h3>
      ${row("longest", "Longest", `${esc(ITEMS[longest[0]].title)}, ${longest[1].minutes} min`)}
      ${row("shortest", "Shortest", `${esc(ITEMS[shortest[0]].title)}, ${shortest[1].minutes} min`)}
      ${row("all", "In all", esc(counts.join(", ")))}
    </section>`;
}
function extentRow(p) {
  const cells = [
    [p.extent.read, "minutes to read now"],
    [p.extent.watch, "minutes to watch later"],
    [p.extent.listen, "minutes to listen later"],
  ].filter(([v]) => v > 0);
  return `<div class="meta-row">${cells
    .map(([v, label]) => `<div class="meta-cell"><b>${v}</b><span class="label">${esc(label)}</span></div>`)
    .join("")}</div>`;
}

/* ---------- page shell ---------- */
function pageShell(ctx, inner, o) {
  const attrs = [
    `data-page="${ctx.n}"`,
    `data-inset="56 74 30 74"`,
    `class="page"`,
    `data-template="${esc(o.template)}"`,
    `data-case="${esc(o.case)}"`,
    o.finding ? `data-finding="${esc(o.finding)}"` : "",
    o.stock ? 'data-stock="green"' : "",
    o.air ? 'data-air="intentional"' : "",
    o.features && o.features.length ? `data-feature="${o.features.join(" ")}"` : "",
    o.role ? `data-role="${o.role}"` : "",
    o.lead ? `data-lead="${o.lead}"` : "",
  ]
    .filter(Boolean)
    .join(" ");
  return `<section ${attrs}>
      <div class="page-body">${inner}</div>
      <div class="folio"><span>${esc(PAPER.name)}</span><span>${ctx.n}</span><span>${esc(BOOK_NAME)}</span></div>
    </section>`;
}
function rh(left, right) {
  return `<header class="rh"><h2 class="sect">${esc(left)}</h2><span class="label label--ink">${esc(right)}</span></header>`;
}
function groupHead(name, count) {
  return `<h2><span class="gname">${esc(name)}</span><span class="label label--ink">${esc(count)}</span></h2>`;
}
function rundownRow(id) {
  const it = ITEMS[id];
  return `<li data-row data-rundown-id="${id}">
      <span class="lt">${titleInline(id)}</span>
      <span class="lc"><span>${esc(it.creator)}</span>${fav(it.creator)}</span>
      <span class="lm">${esc(lengths(it))}</span>
    </li>`;
}
function rundownGroups(gids, exclude, limit) {
  let left = limit === undefined ? Infinity : limit;
  return gids
    .map((gid) => {
      const g = S.groups.find((x) => x.id === gid);
      const lines = g.items.filter((id) => !exclude.has(id)).slice(0, Math.max(0, left));
      left -= lines.length;
      if (!lines.length) return "";
      return `<section class="group">${groupHead(g.label, `${lines.length} items`)}<ul class="lines">${lines.map(rundownRow).join("")}</ul></section>`;
    })
    .join("");
}
function fillLines(d, extra) {
  if (!d.group) return "";
  const exclude = new Set([].concat(d.id || [], d.ids || [], d.a || [], d.b || [], d.band || [], extra || []));
  const html = rundownGroups([d.group], exclude, d.lines);
  return html ? `<div class="poster-group">${html}</div>` : "";
}
const rundownCount = (exclude) => Object.keys(ITEMS).filter((id) => !exclude.has(id)).length;
function pairLine(id, head) {
  const it = ITEMS[id];
  return `<section class="pairing">
      <h3 class="plabel">${esc(head)}</h3>
      <p class="prow"><span class="pt" data-pairing-id="${id}">${titleInline(id)}</span><span class="pk">${esc(it.kind === "upcoming" ? "coming up" : it.kind)}</span><span class="pl">${esc(lengths(it))}</span></p>
    </section>`;
}
function previously(id, reason) {
  const it = ITEMS[id];
  const cont = reason && reason.find(([code]) => code === "continuity");
  const marks = Array.from({ length: it.of }, (_, i) => `<span class="mark${i < it.episode ? " mark--on" : ""}"></span>`).join("");
  return `<div class="prev">
      <p class="pcount"><span class="marks" aria-hidden="true">${marks}</span><span class="pl">Episode ${it.episode} of ${it.of}</span></p>
      ${cont ? `<p class="pwhen"><span>Part ${cont[1].prev} printed ${esc(cont[1].prevDate)}</span></p>` : ""}
    </div>`;
}
/* the cover's and the contents' list of the other features: title, length, page */
function featureList(ctx, ids, max) {
  const rows = ids
    .slice(0, max || ids.length)
    .map((id) => {
      const it = ITEMS[id];
      const pg = ctx.refPage(id);
      return `<li><span class="cl-n"${pg ? ` data-ref-item="${id}"` : ""}>${pg || ""}</span><span class="cl-title">${titleInline(id)}</span><span class="cl-len">${esc(lengths(it))}</span></li>`;
    })
    .join("");
  return `<ul class="cover-lines">${rows}</ul>`;
}
/* =======================================================================================
   Templates, one function each, in the order of page kit §7.1.
   Each returns { inner, opts } for pageShell.
   ======================================================================================= */

/* cover, picture: the lead's picture across the span */
function coverPicture(ctx, d) {
  const lead = ITEMS[d.lead];
  const others = d.features.filter((id) => id !== d.lead);
  return {
    inner: `<div class="cover">
      <header>
        <h1 class="name">The Daily Tea</h1>
        <div class="dateline"><span class="label">${esc(PAPER.date)}</span><span class="label">${esc(BOOK_NAME)}</span><span class="label">For ${esc(PAPER.reader)}</span></div>
      </header>
      <div class="lead-head">
        <p class="label">The lead</p>
        <h2 class="h1 ${d.titleClass || ""}">${titleInline(d.lead)}</h2>
        <p class="byline">${credit(lead, `, ${lengths(lead)}`)}</p>
      </div>
      <div class="cover-art"${d.artExempt ? ` data-art-exempt="${esc(d.artExempt)}"` : ""}>${art(lead, d.artStyle || "width:100%")}</div>
      <div class="cover-rest">${featureList(ctx, others, d.max || 3)}</div>
      <p class="statement">${esc(d.statement)}</p>
      ${extentRow(d)}
    </div>`,
    opts: { template: d.template || "cover, picture", case: d.case, stock: true, air: true, role: "cover", lead: d.lead, features: [d.lead], finding: d.finding },
  };
}

/* cover, portrait: masthead across; key art in the left column; the rest in the right */
function coverPortrait(ctx, d) {
  const lead = ITEMS[d.lead];
  const others = d.features.filter((id) => id !== d.lead);
  return {
    inner: `<div class="cover cover--portrait">
      <header>
        <h1 class="name name--p">The Daily Tea</h1>
        <div class="dateline"><span class="label">${esc(PAPER.date)}</span><span class="label">${esc(BOOK_NAME)}</span><span class="label">For ${esc(PAPER.reader)}</span></div>
      </header>
      <div class="cp-art">${art(lead, d.artStyle || "")}</div>
      <div class="cp-text">
        <div class="lead-head">
          <p class="label">The lead</p>
          <h2 class="h1">${titleInline(d.lead)}</h2>
          <p class="byline">${credit(lead, `, ${lengths(lead)}`)}</p>
        </div>
        ${featureList(ctx, others, d.max || 3)}
        <p class="statement">${esc(d.statement)}</p>
        ${extentRow(d)}
      </div>
    </div>`,
    opts: { template: "cover, portrait", case: d.case, stock: true, air: true, role: "cover", lead: d.lead, features: [d.lead], finding: d.finding },
  };
}

/* cover, type: the lead has no usable picture */
function coverType(ctx, d) {
  const lead = ITEMS[d.lead];
  const others = d.features.filter((id) => id !== d.lead);
  return {
    inner: `<div class="cover">
      <header>
        <h1 class="name">The Daily Tea</h1>
        <div class="dateline"><span class="label">${esc(PAPER.date)}</span><span class="label">${esc(BOOK_NAME)}</span><span class="label">For ${esc(PAPER.reader)}</span></div>
      </header>
      <div class="lead-head">
        <p class="label">The lead</p>
        <h2 class="h1 ${d.titleClass || ""}">${titleInline(d.lead)}</h2>
        ${lead.deck ? `<p class="deck" style="margin-top:4px">${esc(lead.deck)}</p>` : ""}
        <p class="byline">${credit(lead, `, ${lengths(lead)}`)}</p>
      </div>
      <div class="cover-rest">${featureList(ctx, others, d.max || 3)}</div>
      <p class="statement">${esc(d.statement)}</p>
      ${extentRow(d)}
    </div>`,
    opts: { template: "cover, type", case: d.case, stock: true, air: true, role: "cover", lead: d.lead, features: [d.lead], finding: d.finding },
  };
}

/* contents: one row for each feature, the rundown counts at the foot */
function contents(ctx, d) {
  const rows = d.features
    .map((id, i) => {
      const it = ITEMS[id];
      const pg = ctx.refPage(id);
      return `<li><span class="cn">${i + 1}</span><span class="ct">${titleInline(id)}</span>${it.deck ? `<span class="cd">${esc(it.deck)}</span>` : ""}<span class="cm"><span>${esc(it.creator)}</span>${fav(it.creator)}</span><span class="cl"><span>${esc(lengths(it))}</span></span><span class="cp"${pg ? ` data-ref-item="${id}"` : ""}>${pg || ""}</span></li>`;
    })
    .join("");
  const exclude = new Set(d.features.concat(d.paired || []));
  const total = rundownCount(exclude);
  const index = S.groups
    .map((g) => `<span class="ix"><span class="label">${esc(g.label)}</span><span class="ix-n">${g.items.filter((id) => !exclude.has(id)).length} items</span></span>`)
    .join("");
  return {
    inner: `${rh("In this edition", BOOK_NAME)}
     <ol class="contents ${d.spread ? "contents--spread" : ""} ${d.tight ? "contents--tight" : ""}">${rows}</ol>
     <section class="index">
       <span class="label label--ink">The rundown, <span data-rundown-count>${total}</span> more items, page ${ctx.rundownPage}</span>
       <div class="ix-row">${index}</div>
     </section>`,
    opts: { template: "contents", case: d.case, finding: d.finding },
  };
}

/* opener, wide: title, credit and deck across; a landscape picture across; text in two columns */
function openerWide(ctx, d) {
  const it = ITEMS[d.id];
  const notes = ctx.notes;
  return {
    inner: `${rh(d.section || "To read", `${it.minutes} min read`)}
     <h1 class="h1 ${d.titleClass || ""}">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it, `, ${lengths(it)}`)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     <div style="margin-top:14px"${d.artExempt ? ` data-art-exempt="${esc(d.artExempt)}"` : ""}>${art(it, d.artStyle || "width:100%")}</div>
     ${bodyHTML(d.id, d.blocks[0], d.blocks[1], "cols", { done: false })}
     ${d.preview ? `<p class="byline" style="margin-top:6px"><span>${it.minutes} min read. Continues in the reader view.</span></p>` : `<p class="byline" style="margin-top:2px"><span>Continued on page ${ctx.refNext(d.id) || ""}</span></p>`}
     ${notes.length ? `<div class="note-band">${notesHTML(notes)}</div>` : ""}
     ${fillLines(d)}`,
    opts: { template: "opener, wide", case: d.case, stock: !!d.stock, air: !!d.air, features: [d.id], finding: d.finding },
  };
}

/* opener, side: portrait or square picture at the top of the right column, notes under it */
function openerSide(ctx, d) {
  const it = ITEMS[d.id];
  const last = (it.body || []).length - 1;
  const split = d.split === undefined ? Math.floor(last / 2) : d.split;
  return {
    inner: `${rh(d.section || "To read", `${it.minutes} min read`)}
     <h1 class="h1 ${d.titleClass || ""}">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it, `, ${lengths(it)}`)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     <div class="opener-side">
       <div class="os-left">${bodyHTML(d.id, d.blocks[0], split, "single")}</div>
       <div class="os-right">
         <div${d.artExempt ? ` data-art-exempt="${esc(d.artExempt)}"` : ""}>${art(it, d.artStyle || "width:100%")}</div>
         <div class="note-band note-band--one">${notesHTML(ctx.notes)}</div>
         <div style="margin-top:12px">${bodyHTML(d.id, split + 1, d.blocks[1] === undefined ? last : d.blocks[1], "single")}</div>
       </div>
     </div>
     ${d.preview ? `<p class="byline" style="margin-top:8px"><span>${it.minutes} min read. Continues in the reader view.</span></p>` : `<p class="byline" style="margin-top:2px"><span>Continued on page ${ctx.refNext(d.id) || ""}</span></p>`}
     ${fillLines(d)}`,
    opts: { template: "opener, side", case: d.case, stock: !!d.stock, features: [d.id], finding: d.finding },
  };
}

/* opener, type: no picture; the source's first quote set large across the span */
function openerType(ctx, d) {
  const it = ITEMS[d.id];
  return {
    inner: `${rh(d.section || "To read", `${it.minutes} min read`)}
     <h1 class="h1 ${d.titleClass || ""}">${titleInline(d.id)}</h1>
     <p class="byline" style="margin-top:10px">${credit(it, `, ${lengths(it)}`)}</p>
     ${it.deck ? `<p class="deck" style="margin-top:10px">${esc(it.deck)}</p>` : ""}
     <div style="margin-top:16px">${bodyHTML(d.id, d.blocks[0], d.blocks[1], "cols", { done: false })}</div>
     ${d.preview ? `<p class="byline" style="margin-top:6px"><span>${it.minutes} min read. Continues in the reader view.</span></p>` : `<p class="byline" style="margin-top:2px"><span>Continued on page ${ctx.refNext(d.id) || ""}</span></p>`}
     ${ctx.notes.length ? `<div class="note-band">${notesHTML(ctx.notes)}</div>` : ""}
     ${fillLines(d)}`,
    opts: { template: "opener, type", case: d.case, stock: !!d.stock, features: [d.id], finding: d.finding },
  };
}

/* continuation: the rest of a body; the notes close the last column */
function continuation(ctx, d) {
  const it = ITEMS[d.id];
  const from = ctx.refNext(d.id);
  return {
    inner: `${rh(d.section || "To read", `${it.minutes} min read`)}
     <p class="byline"><span>Continued from page ${from || ""}</span></p>
     <div style="margin-top:12px">${bodyHTML(d.id, d.blocks[0], d.blocks[1], "cols cols--long")}</div>
     ${ctx.notes.length ? `<div class="note-band note-band--${Math.min(ctx.notes.length, 2)} col-close">${notesHTML(ctx.notes)}</div>` : ""}`,
    opts: { template: "continuation", case: d.case, features: [d.id], finding: d.finding },
  };
}

/* read pair: a preview across the span, a rule, a short with its picture beside the text */
function readPair(ctx, d) {
  const a = ITEMS[d.a];
  const b = ITEMS[d.b];
  return {
    inner: `${rh("To read", "Two reads")}
     <h2 class="h1 h1--s">${titleInline(d.a)}</h2>
     <p class="byline" style="margin-top:8px">${credit(a, `, ${lengths(a)}`)}</p>
     ${a.deck ? `<p class="deck" style="margin-top:8px;font-size:15.5px">${esc(a.deck)}</p>` : ""}
     <div style="margin-top:10px">${bodyHTML(d.a, d.blocks[0], d.blocks[1], "single")}</div>
     <p class="byline" style="margin-top:6px"><span>${a.minutes} min read. Continues in the reader view.</span></p>
     <div class="note-band">${notesHTML(ctx.notes.filter((x) => x.id === d.a))}</div>
     <div class="rule-sep"></div>
     <section class="short ${b.art ? "" : "short--type"}">
       <div class="short-text">
         <p class="label">To read, ${b.minutes} min</p>
         <h3 class="h2" style="margin-top:6px">${titleInline(d.b)}</h3>
         <p class="byline" style="margin-top:6px">${credit(b)}</p>
         ${b.deck ? `<p class="deck" style="font-size:15.5px;margin-top:8px">${esc(b.deck)}</p>` : ""}
         <div class="cols" style="margin-top:12px;columns:1">${(b.body || []).slice(0, d.shortBlocks).map((x, i) => blockHTML(x, d.b, i)).join("")}</div>
         <div class="note-band note-band--one">${notesHTML(ctx.notes.filter((x) => x.id === d.b))}</div>
       </div>
       ${b.art ? `<div class="short-art">${art(b, "width:100%")}</div>` : ""}
     </section>`,
    opts: { template: "read pair", case: d.case, features: [d.a, d.b], finding: d.finding },
  };
}

/* read briefs: three or four previews of one or two paragraphs, two to a row */
function readBriefs(ctx, d) {
  const cells = d.ids
    .map((id) => {
      const it = ITEMS[id];
      return `<section class="brief">
        <h2 class="h2 h2--s">${titleInline(id)}</h2>
        <p class="byline" style="margin-top:6px">${credit(it, `, ${lengths(it)}`)}</p>
        ${it.deck ? `<p class="deck" style="font-size:15px;margin-top:6px">${esc(it.deck)}</p>` : ""}
        <div class="single" style="margin-top:8px">${bodyHTML(id, d.blocks[id][0], d.blocks[id][1], "single")}</div>
        <p class="byline" style="margin-top:5px"><span>${it.minutes} min read. Continues in the reader view.</span></p>
        <div class="note-band note-band--one">${notesHTML(ctx.notes.filter((x) => x.id === id))}</div>
      </section>`;
    })
    .join("");
  return {
    inner: `${rh("To read", `${d.ids.length} more Reads`)}\n     <div class="briefs">${cells}${d.group ? `<div class="group-fill">${rundownGroups([d.group], new Set((d.ids || []).concat(d.exclude || [])), d.lines)}</div>` : ""}</div>`,
    opts: { template: "read briefs", case: d.case, features: d.ids, finding: d.finding },
  };
}

/* a notice in a band cell */
function bandCell(ctx, id, opts) {
  const it = ITEMS[id];
  const reason = S.featureReasons[id] || [];
  return `<div class="cell"${opts.artExempt ? ` data-art-exempt="${esc(opts.artExempt)}"` : ""}>
      ${art(it, opts.artStyle)}
      <p class="label">${esc(it.series ? it.series : it.creator)}</p>
      <h3 class="h2 h2--s" style="margin-top:6px">${titleInline(id)}</h3>
      ${it.of ? previously(id, reason) : ""}
      <p class="byline" style="margin-top:5px"><span>${esc(it.series ? it.creator : it.when)}${fav(it.creator)}, ${esc(it.series ? `${it.when}, ` : "")}${esc(lengths(it))}</span></p>
      ${notesHTML(ctx.notes.filter((x) => x.id === id))}
    </div>`;
}

/* watch bands: two bands, one above the other */
function watchBands(ctx, d) {
  return {
    inner: `${rh("To watch", d.right || "Four new")}
     <div class="band ${d.bandClass || "band--tall"}">${bandCell(ctx, d.a[0], d)}${bandCell(ctx, d.a[1], d)}</div>
     ${d.pair ? pairLine(d.pair[0], d.pair[1]) : ""}
     <div class="rule-sep" style="margin-top:14px"></div>
     <div class="band ${d.bandClassB || "band--wide"}" style="margin-top:16px">${bandCell(ctx, d.b[0], d)}${bandCell(ctx, d.b[1], d)}</div>
     ${fillLines(d)}`,
    opts: { template: d.template || "watch bands", case: d.case, features: d.a.concat(d.b), finding: d.finding },
  };
}

/* watch lead: one notice large across the span with its picture grown, then a band or a
   pairing, then the group's rundown lines */
function watchLead(ctx, d) {
  const it = ITEMS[d.id];
  const cells = (d.band || [])
    .map((id) => {
      const o = ITEMS[id];
      return `<div class="cell">
        ${art(o, "width:100%")}
        <p class="label">${esc(o.series || o.creator)}</p>
        <h3 class="h3" style="margin-top:5px">${titleInline(id)}</h3>
        ${o.of ? previously(id, S.featureReasons[id] || []) : ""}
        <p class="byline" style="margin-top:4px"><span>${esc(o.series ? o.creator : o.when)}${fav(o.creator)}, ${esc(lengths(o))}</span></p>
      </div>`;
    })
    .join("");
  const exclude = new Set([d.id].concat(d.band || [], d.pairs || []));
  return {
    inner: `${rh("To watch", `${it.minutes} min`)}
     <div class="wlead ${(d.picw || 420) > 336 ? "wlead--stack" : ""}" style="--picw:${d.picw || 420}px">
       <div class="wl-art">${art(it, "width:100%")}</div>
       <div class="wl-text">
         <p class="label">${esc(it.series || it.creator)}</p>
         <h1 class="${d.big ? "h1" : "h1 h1--s"}" style="margin-top:8px">${titleInline(d.id)}</h1>
         ${it.of ? previously(d.id, S.featureReasons[d.id] || []) : ""}
         <p class="byline" style="margin-top:8px"><span>${esc(it.creator)}${fav(it.creator)}, ${esc(it.when)}, ${esc(lengths(it))}</span></p>
         <div class="poster-notes">${notesHTML(ctx.notes.filter((x) => x.id === d.id))}</div>
         ${(d.pairs || []).map(([id, head]) => pairLine(id, head)).join("")}
       </div>
     </div>
     ${d.band && d.band.length ? `<div class="rule-sep" style="margin-top:16px"></div><div class="band" style="margin-top:14px">${cells}</div>` : ""}
     ${d.group ? `<div class="poster-group">${rundownGroups([d.group], exclude, d.lines)}</div>` : ""}`,
    opts: { template: "watch lead", case: d.case, features: [d.id].concat(d.band || []), finding: d.finding },
  };
}

/* listen: an album as the feature; the sleeve grown, the tracks in two columns, the note beside */
function listen(ctx, d) {
  const album = ITEMS[d.id];
  const tracks = album.tracks.map((t, i) => `<li><span class="tn">${String(i + 1).padStart(2, "0")}</span><span>${esc(t)}</span></li>`).join("");
  const style = d.sleeve ? `width:${d.sleeve}px` : "width:100%";
  return {
    inner: `${rh("To listen", `${album.minutes} min`)}
     <div class="title-row"><h2 class="h1">${titleInline(d.id)}</h2>
       <p class="byline">${credit(album, `, ${album.when}, ${lengths(album)}`)}${sample(album)}</p></div>
     ${album.art ? `<div class="album-cover"${d.artExempt ? ` data-art-exempt="${esc(d.artExempt)}"` : ""}>${art(album, style)}</div>` : ""}
     <div class="album-foot">
       <div><p class="label">Tracks</p><ul class="tracklist">${tracks}</ul></div>
       <aside class="rail">${notesHTML(ctx.notes)}</aside>
     </div>
     ${d.group ? `<div class="poster-group">${rundownGroups([d.group], new Set([d.id].concat(d.exclude || [])))}</div>` : ""}`,
    opts: { template: d.template || "listen", case: d.case, features: [d.id], finding: d.finding },
  };
}

/* listen mixed: the sleeve in the left column with the tracks under it; the other notices
   stacked in the right column */
function listenMixed(ctx, d) {
  const album = ITEMS[d.id];
  const tracks = album.tracks.map((t, i) => `<li><span class="tn">${String(i + 1).padStart(2, "0")}</span><span>${esc(t)}</span></li>`).join("");
  const others = d.others
    .map((id) => {
      const it = ITEMS[id];
      return `<section class="stack">
        ${art(it, "width:100%")}
        <p class="label">${esc(it.creator)}${sample(it)}</p>
        <h3 class="h3" style="margin-top:5px">${titleInline(id)}</h3>
        <p class="byline" style="margin-top:4px"><span>${esc(it.when)}, ${esc(lengths(it))}</span></p>
        ${notesHTML(ctx.notes.filter((x) => x.id === id))}
      </section>`;
    })
    .join("");
  return {
    inner: `${rh("To listen", `${album.minutes} min`)}
     <div class="listen-mixed">
       <div class="lm-left">
         <h2 class="h2">${titleInline(d.id)}</h2>
         <p class="byline" style="margin-top:6px">${credit(album, `, ${lengths(album)}`)}${sample(album)}</p>
         <div style="margin-top:12px">${art(album, "width:100%")}</div>
         <p class="label" style="margin-top:12px">Tracks</p>
         <ul class="tracklist">${tracks}</ul>
         ${notesHTML(ctx.notes.filter((x) => x.id === d.id))}
       </div>
       <div class="lm-right">${others}</div>
     </div>
     ${fillLines(d, d.others)}`,
    opts: { template: "listen mixed", case: d.case, features: [d.id].concat(d.others), finding: d.finding },
  };
}

/* back, short: up to twelve rows in one column at the row measure; the end at the foot */
function backShort(ctx, d) {
  const exclude = new Set(d.exclude || []);
  const count = rundownCount(exclude);
  return {
    inner: `${rh("The rundown", `${count} more items`)}
     <div class="groups ${d.tight ? "rundown--tight" : ""}">${rundownGroups(d.groups, exclude)}</div>
     <div class="endbar">
       <div class="end"><span class="e">The end of the edition</span><span class="s">${d.features} features, <span data-rundown-count>${count}</span> in the rundown.</span></div>
       ${numbersPanel()}
     </div>`,
    opts: { template: d.template || "back, short", case: d.case, finding: d.finding },
  };
}

/* back, long: the groups in two columns; the end and the numbers across the span at the foot */
function backCols(gids, exclude, perCol) {
  const rows = [];
  let total = 0;
  gids.forEach((gid) => {
    const g = S.groups.find((x) => x.id === gid);
    const lines = g.items.filter((id) => !exclude.has(id));
    if (!lines.length) return;
    total = lines.length;
    lines.forEach((id, i) => rows.push({ id, g, count: total, head: i === 0 }));
  });
  const columns = [[], []];
  rows.forEach((r, i) => columns[i < perCol ? 0 : 1].push(r));
  return columns
    .map((col) => {
      let out = "";
      let open = false;
      for (const r of col) {
        if (r.head) {
          if (open) out += "</ul></section>";
          out += `<section class="group">${groupHead(r.g.label, `${r.count} items`)}<ul class="lines">`;
          open = true;
        } else if (!open) {
          // a group that starts in the column before goes on here, without a second head
          out += '<ul class="lines">';
          open = true;
        }
        out += rundownRow(r.id);
      }
      if (open) out += "</ul></section>";
      return `<div class="bcol">${out}</div>`;
    })
    .join("");
}
function backLong(ctx, d) {
  const exclude = new Set(d.exclude || []);
  const count = rundownCount(exclude);
  return {
    inner: `${rh("The rundown", `${count} more items`)}
     <div class="backcols ${d.tight ? "rundown--tight" : ""}">${backCols(d.groups, exclude, d.perCol || 18)}</div>
     <div class="endbar endbar--foot">
       <div class="end"><span class="e">The end of the edition</span><span class="s">${d.features} features, <span data-rundown-count>${count}</span> in the rundown.</span></div>
       ${numbersPanel()}
     </div>`,
    opts: { template: "back, long", case: d.case, finding: d.finding },
  };
}

/* =======================================================================================
   The reasons each item carries, and the edition each drawing implies.
   ======================================================================================= */
S.featureReasons = {
  al: [["favourite", { who: "Léa Nakagawa" }], ["fit", { minutes: 11 }]],
  aw: [["freshness", { when: "this morning" }]],
  ah: [["rarity", { who: "Zoë Marchetti", every: "every other month" }], ["freshness", { when: "yesterday" }]],
  ap: [["freshness", { when: "this morning" }]],
  aq: [["favourite", { who: "Ana Belén Ríos" }], ["rarity", { who: "Ana Belén Ríos", every: "twice a year" }], ["fit", { minutes: 7 }]],
  ao: [["rarity", { who: "Nell Adjei", every: "about once a season" }]],
  as: [["freshness", { when: "this morning" }]],
  at: [["fit", { minutes: 13 }], ["freshness", { when: "yesterday" }]],
  ay: [["rarity", { who: "Nell Adjei", every: "about once a season" }]],
  b1: [["preview", { minutes: 18 }], ["fit", { minutes: 18 }]],
  b2: [["rarity", { who: "Fen & Feather", every: "every six weeks" }]],
  b3: [["freshness", { when: "yesterday" }]],
  b4: [["fit", { minutes: 5 }]],
  ej: [["continuity", { series: "霧の港", prev: 7, prevDate: "Saturday 7 November" }]],
  e1: [["continuity", { series: "Rookery", prev: 2, prevDate: "Saturday 7 November" }]],
  e2: [["continuity", { series: "The Salt Road", prev: 11, prevDate: "Friday 6 November" }]],
  e3: [["freshness", { when: "yesterday" }]],
  en: [["continuity", { series: "Tidewater", prev: 4, prevDate: "Wednesday 4 November" }]],
  v1: [["favourite", { who: "Ondine Fabre" }]],
  v2: [["freshness", { when: "yesterday" }]],
  v3: [["rarity", { who: "Workbench Weekly", every: "once a month" }]],
  v4: [["freshness", { when: "Tuesday" }]],
  v5: [],
  m1: [["rarity", { who: "Mackerel Sky", every: "once a year" }]],
  m2: [["rarity", { who: "Vesna Ilić", every: "every two years" }]],
  m3: [],
  s1: [["freshness", { when: "today" }]],
  p1: [["rarity", { who: "Workbench Weekly", every: "once a month" }]],
};

/* The edition a drawing implies: its features, its pairing lines, and the three numbers
   the cover prints. Everything is computed from the pool, never typed. */
function ed(features, paired) {
  const pairs = paired || [];
  const sum = (kinds) =>
    features.reduce((t, id) => (kinds.includes(ITEMS[id].kind) ? t + (ITEMS[id].minutes || 0) : t), 0);
  const extent = { read: sum(["article"]), watch: sum(["episode", "video"]), listen: sum(["album", "track", "podcast"]) };
  const rest = Object.keys(ITEMS).length - features.length - pairs.length;
  const statement = `${extent.read} minutes to read. ${features.length} feature${features.length === 1 ? "" : "s"}. ${rest} more besides.`;
  return { features, paired: pairs, extent, statement, rest };
}
const POOL = Object.keys(ITEMS);
const notThese = (keep) => POOL.filter((id) => !keep.includes(id));

/* =======================================================================================
   The book. One drawing per entry: { tpl, name, fn, d }. The name is the hard case.
   ======================================================================================= */
const BOOK = [];
const page = (tpl, name, fn, d) => {
  const desc = Object.assign({ case: name, template: tpl }, d);
  // the features whose notes and page numbers this page settles: a cover settles its lead
  const shown = tpl.startsWith("cover")
    ? d.lead ? [d.lead] : []
    : tpl === "contents"
      ? []
      : Array.isArray(d.features)
        ? d.features
        : [];
  BOOK.push({ tpl, name, fn, d: desc, shown });
};

/* ---- cover, picture ---- */
page("cover, picture", "a lead title of 119 characters, on a 3:2 picture", coverPicture,
  Object.assign(ed(["al", "as", "at", "ay"]), {
    lead: "al", titleClass: "h1--44", artStyle: "width:549px;margin-left:auto;margin-right:auto", max: 1, tight: true,
    finding: "A 119-character lead title plus a 3:2 picture does not fit the cover at the sizes §3 and §5a allow: with the title at §3's 44 px floor and the picture at §5a's 85% floor, the statement and the minutes still run 38 px past the content area. The page prints one feature in its list instead of three.",
    artExempt: "the article's picture at 85%, the smallest §5a allows: 549 px of the 646 px content width, so that a 119-character title and the list both stay on the page",
  }));
page("cover, picture", "a two-word title, a 4:3 picture, and all three lengths", coverPicture,
  Object.assign(ed(["as", "ej", "b1", "m1"]), { lead: "as" }));
page("cover, picture", "a 3:1 picture across the span", coverPicture,
  Object.assign(ed(["ap", "ah", "b3", "v1"]), { lead: "ap" }));

/* ---- cover, portrait ---- */
const PORTRAIT_FINDING = "§7.1 puts the picture in the left column for the full height. A 2:3 picture in a 306 px column is 459 px tall in a 963 px content area, and §5a's 160% (490 px wide) is wider than the column and leaves no room for the second column. The largest lawful portrait is the column width, so 504 px of the left column is empty.";
page("cover, portrait", "an episode leads, with its title set in Japanese", coverPortrait,
  Object.assign(ed(["ej", "e1", "v1", "m1"]), { lead: "ej", finding: PORTRAIT_FINDING }));
page("cover, portrait", "a 2:3 picture that cannot fill the column's height", coverPortrait,
  Object.assign(ed(["ao", "al", "b1", "as"]), { lead: "ao", finding: PORTRAIT_FINDING }));
page("cover, portrait", "a short edition: the list holds every other feature", coverPortrait,
  Object.assign(ed(["e2", "v1", "m1"]), { lead: "e2", max: 99, finding: PORTRAIT_FINDING }));

/* ---- cover, type ---- */
page("cover, type", "a two-word title at the largest size, with no deck", coverType,
  Object.assign(ed(["aw", "ah", "b2"]), { lead: "aw" }));
page("cover, type", "a title of 119 characters and a deck, with no picture", coverType,
  Object.assign(ed(["at", "al", "b1", "aq"]), { lead: "at", titleClass: "h1--44" }));
page("cover, type", "no deck and no picture, in a short edition", coverType,
  Object.assign(ed(["b2", "b4", "as"]), { lead: "b2", max: 99 }));

/* ---- contents ---- */
page("contents", "four features, the fewest that carry a contents page", contents,
  Object.assign(ed(["al", "ah", "aw", "b2"]), { spread: true }));
page("contents", "eight features, one of them without a deck", contents,
  Object.assign(ed(["al", "ej", "ah", "v1", "b1", "m2", "b3", "e2"]), { tight: true }));
page("contents", "a group with nothing left in the rundown", contents,
  Object.assign(ed(["m1", "m2", "m3", "s1", "p1", "r9", "r10", "al", "aw"]), { tight: true }));

/* ---- opener, wide ---- */
page("opener, wide", "a 3:2 picture across the span, on the stock colour", openerWide,
  Object.assign(ed(["al"]), {
    id: "al", blocks: [0, 1], stock: true, air: true, lead: "al", skipNotes: true, titleClass: "h1--44",
    artStyle: "width:549px", artExempt: "the article's picture at 85% of the content width, to leave the lead's text its room",
  }));
page("opener, wide", "the article's picture at the smallest size §5a allows (85%)", openerWide,
  Object.assign(ed(["ap"]), {
    id: "ap", blocks: [0, 4], artStyle: "width:549px;margin-left:auto;margin-right:auto", preview: true,
    artExempt: "the article's picture at 85% of the content width: 549 px of 646",
  }));
page("opener, wide", "a 16:9 picture, and §5a's 115% that the content area cannot hold", openerWide,
  Object.assign(ed(["b1"]), {
    id: "b1", blocks: [0, 1], artStyle: "width:100%", preview: true,
    finding: "§5a lets an article's picture grow to 115% of its ideal size. An opener-wide picture's ideal is already the full content width (646 px), so the largest lawful size is 100%, and the 115% step cannot be used on this template.",
  }));

/* ---- opener, side ---- */
page("opener, side", "a 2:3 picture at 85%, its notes under it, text continuing below", openerSide,
  Object.assign(ed(["ao"]), {
    id: "ao", blocks: [0, 3], split: 3, preview: true, artStyle: "width:260px",
    artExempt: "the article's picture at 85% of the column, the smallest §5a allows, so that the text under it has room",
  }));
page("opener, side", "a 1:1 picture and three reasons under it", openerSide,
  Object.assign(ed(["aq"]), { id: "aq", blocks: [0, 3], split: 3, artStyle: "width:100%" }));
page("opener, side", "a two-word title and a body with a heading every second paragraph", openerSide,
  Object.assign(ed(["ay"]), {
    id: "ay", blocks: [0, 3], split: 3, group: "read", lines: 3, artStyle: "width:220px",
    artExempt: "the article's picture at 85% of the column, so that the text under it has room",
  }));

/* ---- opener, type ---- */
page("opener, type", "no picture and no deck, which §11 does not specify", openerType,
  Object.assign(ed(["aw"]), {
    id: "aw", blocks: [0, 4], preview: true, group: "read", lines: 2,
    finding: "§11 lists “an opener with no picture and no deck on a long article that prints in full” as not specified. This page draws the type opener with the body alone: there is no quote to set across the span, because the source wrote none.",
  }));
page("opener, type", "a title of 119 characters, and the source's first quote across the span", openerType,
  Object.assign(ed(["at"]), { id: "at", blocks: [0, 5], preview: true, titleClass: "h1--44" }));
page("opener, type", "a body with a heading every second paragraph and no quote", openerType,
  Object.assign(ed(["ah"]), { id: "ah", blocks: [0, 8], preview: true, group: "read", lines: 1 }));

/* ---- continuation ---- */
page("continuation", "a picture from the body in its column, notes closing the last", continuation,
  Object.assign(ed(["al"]), { id: "al", blocks: [3, 12] }));
page("continuation", "a twelve-paragraph wall continued, with no notes", continuation,
  Object.assign(ed(["aw"]), { id: "aw", blocks: [1, 11] }));
page("continuation", "the rest of the body is one paragraph", continuation,
  Object.assign(ed(["b1"]), {
    id: "b1", blocks: [1, 1],
    finding: "§7.1 says nothing may follow the last line of the text on a continuation page, and §8's fill ladder has no step that a continuation may take. A body with one paragraph left leaves two thirds of the page empty.",
  }));

/* ---- read pair ---- */
page("read pair", "a preview with a deck, and a short with a 3:2 picture", readPair,
  Object.assign(ed(["b1", "b3"]), { a: "b1", b: "b3", blocks: [0, 2], group: "read", lines: 5, shortBlocks: 1 }));
page("read pair", "a preview with no deck and no picture", readPair,
  Object.assign(ed(["b2", "as"]), { a: "b2", b: "as", blocks: [0, 1], shortBlocks: 2 }));
page("read pair", "a short with no picture, so the text has no second column", readPair,
  Object.assign(ed(["at", "b4"]), { a: "at", b: "b4", blocks: [0, 0], group: "read", lines: 4, shortBlocks: 2 }));

/* ---- read briefs ---- */
page("read briefs", "three briefs, with the group's lines in the empty cell", readBriefs,
  Object.assign(ed(["b1", "b2", "b3"]), {
    ids: ["b1", "b2", "b3"], blocks: { b1: [0, 1], b2: [0, 1], b3: [0, 0] }, group: "read", lines: 4,
    finding: "§7.1 says “three or four reads … two to a row”. Three reads leave one cell of the second row empty, so §8's ladder step 3 fills it with the group's rundown lines; the kit does not say what to do with that cell.",
  }));
page("read briefs", "four briefs in two rows", readBriefs,
  Object.assign(ed(["b1", "b2", "b3", "b4"]), { ids: ["b1", "b2", "b3", "b4"], blocks: { b1: [0, 0], b2: [0, 0], b3: [0, 0], b4: [0, 0] } }));
page("read briefs", "a 119-character title beside a two-word title", readBriefs,
  Object.assign(ed(["at", "ay", "b2", "b4"]), { ids: ["at", "ay", "b2", "b4"], blocks: { at: [0, 0], ay: [0, 1], b2: [0, 1], b4: [0, 0] } }));

/* ---- watch bands ---- */
page("watch bands", "two episodes above two videos", watchBands,
  Object.assign(ed(["ej", "e1", "v1", "v2"]), { a: ["ej", "e1"], b: ["v1", "v2"], group: "watch", lines: 0,
    artExempt: "the 2:3 key art at 54% of the cell, the size a band gives a portrait: at the full cell width it is 459 px tall and two bands will not fit one page" }));
page("watch bands", "four videos, their stills at the smallest size §5a allows (60%)", watchBands,
  Object.assign(ed(["v1", "v3", "v4", "v5"]), {
    a: ["v1", "v3"], b: ["v4", "v5"], bandClass: "band--small", bandClassB: "band--small", group: "watch", lines: 5,
    artExempt: "the video stills at 60% of the cell, the smallest §5a allows: 184 px of 306",
  }));
page("watch bands", "four episodes: the first of three, the last of twelve, and one with no art", watchBands,
  Object.assign(ed(["ej", "e2", "e3", "en"]), { a: ["ej", "e2"], b: ["e3", "en"], bandClass: "band--small", bandClassB: "band--small", group: "watch", lines: 1,
    artExempt: "the 2:3 key art at 44% of the cell, so that two bands of episodes fit one page" }));

/* ---- watch lead ---- */
page("watch lead", "one episode large, with the key art at 160% of its cell", watchLead,
  Object.assign(ed(["ej", "u1"]), { id: "ej", picw: 420, pairs: [["u1", "Also from Studio Kōhaku"]],
    artExempt: "the 2:3 key art at 420 px of the 646 px span",
    finding: "§5a lets key art grow to 160% of its cell (490 px, 735 px tall). At that size the notice's series label, title, marks, credit and note have 182 px of the 963 px page and need about 250. The picture prints at 440 px (144%) instead: the largest size at which the notice's own parts also fit." }));
page("watch lead", "a video still at 160% of its cell, and two more videos under it", watchLead,
  Object.assign(ed(["v2", "v4", "v5"]), { id: "v2", picw: 490, band: ["v4", "v5"], group: "watch", lines: 1,
    artExempt: "the 16:9 still at 490 px of the 646 px span" }));
page("watch lead", "an episode with no art, so the notice prints in its text form", watchLead,
  Object.assign(ed(["en", "e1", "e3"]), { id: "en", picw: 300, band: ["e1", "e3"], group: "watch", lines: 0,
    artExempt: "the 2:3 key art at 44% of its band cell, so that two bands and the group's lines fit" }));

/* ---- listen ---- */
page("listen", "an album of 22 tracks, its sleeve as large as the tracks allow", listen,
  Object.assign({ id: "m2", sleeve: 430, artExempt: "the sleeve at 430 px of the 646 px span: at the full span the 22 tracks cannot also print" }, {
    finding: "§7.1 grows the sleeve to the span. A 1:1 sleeve 646 px wide is 646 px tall and leaves 280 px for 22 tracks, which need about 330 px at the approved track measure. The sleeve prints at 430 px instead: the largest size at which the tracks also fit.",
  }));
page("listen", "an album of three tracks, the sleeve grown to the span", listen, { id: "m1" });
page("listen", "an album with no sleeve", listen, { id: "m3", group: "listen", lines: 8 });

/* ---- listen mixed ---- */
page("listen mixed", "a three-track album and two other notices", listenMixed,
  Object.assign({ id: "m1", others: ["s1", "p1", "r9", "r10"] }, { group: "listen", lines: 1 }));
page("listen mixed", "a 22-track album in the left column", listenMixed,
  Object.assign({ id: "m2", others: ["s1", "r9", "r10"], sleeve: 184 }, {
    finding: "§7.1 puts the sleeve in the left column with the tracks under it. A 1:1 sleeve 306 px wide plus 22 tracks at the approved track measure is taller than the 963 px content area, so the track list cannot sit under the sleeve in one column.",
  }));
page("listen mixed", "an album with no sleeve, and two notices with no picture", listenMixed,
  Object.assign({ id: "m3", others: ["p1", "r10", "s1"] }, { group: "listen", lines: 3 }));

/* ---- back, short ---- */
page("back, short", "four rundown rows", backShort,
  Object.assign({ groups: ["read", "watch", "listen", "ahead"], exclude: notThese(["r1", "v3", "r9", "r13"]) }, {
    finding: "§7.1 lets a short rundown page carry up to twelve rows and puts the end at the foot. With four rows, §8's fill ladder has no step that adds material to a page whose groups are already complete, so the page stands short, as §8 says to report.",
  }));
page("back, short", "twelve rundown rows, the most this template carries", backShort,
  { groups: ["read", "watch", "listen", "ahead"], tight: true, exclude: notThese(["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "r10", "r11", "r12"]) });
page("back, short", "a group with one item, and a group with nothing left", backShort,
  { groups: ["read", "watch", "listen", "ahead"], exclude: notThese(["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "v5", "r10"]) });

/* ---- back, long ---- */
page("back, long", "thirteen rows, so the groups take two columns", backLong,
  { perCol: 7, groups: ["read", "watch", "listen", "ahead"], exclude: notThese(["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "v5", "r9", "r10", "r11", "r12"]),
    finding: "back, short carries twelve rows and back, long is for more. Thirteen rows take the two-column template and leave both columns more than half empty: §8's ladder has no step that adds material to a rundown whose groups are already complete. A template for thirteen rows, or a twelve-row limit read as a guide, would fix it." });
page("back, long", "the most rows one page holds, where §7.1 says forty", backLong,
  { perCol: 10, groups: ["read", "watch", "listen", "ahead"], tight: true,
    exclude: notThese(["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "v5", "r9", "r10", "r11", "r12", "r13", "r14", "b1", "b2", "b3", "b4", "at"]),
    finding: "§7.1 says a long rundown continues on a second page past about forty rows. In the two columns this template gives (304 px each) a title wraps to two lines and a row is about 70 px, so one page holds twenty rows and the second page is needed past about twenty, not forty. This page prints twenty: the most that fits." });
page("back, long", "a group with one item, and a group with nothing left", backLong,
  { perCol: 7, groups: ["read", "watch", "listen", "ahead"],
    exclude: notThese(["r1", "r2", "r3", "r4", "r5", "r6", "b1", "b2", "b3", "b4", "at", "r7", "r8", "r11"]) });

/* "features" on a rundown page is the count the edition statement prints: every item of
   the pool is a feature, a pairing line, or a rundown row. */
BOOK.forEach((p) => {
  if (p.d.exclude && p.d.features === undefined) p.d.features = p.d.exclude.length;
  else if (p.d.exclude) p.d.features = p.d.exclude.length;
});

/* =======================================================================================
   Numbering: the notes run 1 to N in page order, and a page that the cover rule or the
   continuation rule keeps clear of notes does not consume its feature's notes.
   ======================================================================================= */
const PAGE_RANGE = { morning: [0, 40], weekend: [40, 99] };
function notePlan() {
  const plan = BOOK.map(() => []);
  const done = new Set();
  let n = 0;
  BOOK.forEach((p, i) => {
    if (p.tpl.startsWith("cover") || p.tpl === "contents" || p.d.skipNotes) return;
    const ids = p.shown || [];
    ids.forEach((id) => {
      if (done.has(id)) return;
      done.add(id);
      (S.featureReasons[id] || []).forEach(([code, params]) => {
        const rt = S.reasonText[code];
        let says = rt.says;
        for (const k in params) says = says.split("{" + k + "}").join(String(params[k]));
        plan[i].push({ n: ++n, id, setby: SET_BY[rt.control] || rt.control, says });
      });
    });
  });
  return plan;
}
const PLAN = notePlan();

/* The page of this book that prints an item: the first page it appears on, as a feature or
   as a rundown row. The book is drawn once with no numbers to read that off the pages, and
   then drawn again with the numbers filled in. */
let FEATURE_PAGE = {};
function readRefMap(html) {
  const box = document.createElement("div");
  box.innerHTML = html;
  const map = {};
  for (const page of box.querySelectorAll("[data-page]")) {
    const n = page.dataset.page;
    const ids = (page.dataset.feature || "").split(/\s+/).filter(Boolean).concat([...page.querySelectorAll("[data-rundown-id]")].map((x) => x.dataset.rundownId));
    for (const id of ids) if (map[id] === undefined) map[id] = Number(n);
  }
  return map;
}
function ctxFor(i) {
  const featureAt = (from, to, id) => {
    for (let k = from; k < to; k += to > from ? 1 : -1) {
      const f = BOOK[k] && BOOK[k].shown;
      if (Array.isArray(f) && f.includes(id)) return k + 1;
    }
    return null;
  };
  return {
    n: i + 1,
    notes: PLAN[i] || [],
    rundownPage: BOOK.findIndex((p) => Array.isArray(p.d.groups)) + 1,
    refPage: (id) => FEATURE_PAGE[id] || null,
    refNext: (id) => featureAt(i + 1, BOOK.length, id),
    refPrev: (id) => featureAt(i - 1, -1, id),
  };
}
function drawPage(i) {
  const c = ctxFor(i);
  const r = BOOK[i].fn(c, BOOK[i].d);
  return pageShell(c, r.inner, r.opts);
}

/* =======================================================================================
   The reader chrome: the paper's name, the colour choice, the template choice, the turn
   controls, and the case that the page in view draws. Nothing of this prints on a page.
   ======================================================================================= */
const COLOURS = {
  house: { stock: "#31423a", accent: "#9c7538", paper: "#f2eee4", ink: "#1b221f", chalk: "#efe9db", soft: "#d8b276" },
  oxblood: { stock: "#4a2028", accent: "#8c3b2e", paper: "#f2ece2", ink: "#20191a", chalk: "#f0e6dc", soft: "#d9988a" },
  harbour: { stock: "#22303f", accent: "#2f6076", paper: "#eceee9", ink: "#161c22", chalk: "#e8eef0", soft: "#9dc0cc" },
  none: { stock: "#ffffff", accent: "#000000", paper: "#ffffff", ink: "#000000", chalk: "#000000", soft: "#3d3d3d" },
};
const hex = (h) => h.replace("#", "").match(/../g).map((x) => parseInt(x, 16));
const mix = (a, b, t) => "#" + hex(a).map((v, i) => Math.round(v * (1 - t) + hex(b)[i] * t).toString(16).padStart(2, "0")).join("");
const luma = (h) => { const [r, g, b] = hex(h).map((v) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [luma(a), luma(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
function fromLead() {
  const lead = BOOK[state.index].d.lead || BOOK[state.index].d.id || "al";
  const it = ITEMS[lead];
  const pal = (it.art && it.art.palette) || ["#31423a", "#9c7538", "#efe9db"];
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
  document.querySelectorAll("[data-colour]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.colour === key)));
}

const state = { index: 0, twoUp: false, printing: false };
const stage = document.getElementById("stage");
const spread = document.getElementById("spread");
const counter = document.getElementById("counter");
const banner = document.getElementById("banner");
const prevBtn = document.getElementById("prev");
const nextBtn = document.getElementById("next");
const reader = document.getElementById("reader");
const rsheet = document.getElementById("rsheet");
const rlabel = document.getElementById("rlabel");
let lastFocus = null;

function render() {
  const total = BOOK.length;
  state.twoUp = !state.printing && window.innerWidth >= 1180;
  const count = state.twoUp ? Math.min(2, total - state.index) : 1;
  let html = "";
  if (state.printing) {
    for (let i = 0; i < total; i++) html += drawPage(i);
  } else {
    for (let i = 0; i < count; i++) html += drawPage(state.index + i);
  }
  spread.innerHTML = html;
  counter.textContent = state.printing ? `${total} pages` : count === 2 ? `${state.index + 1}\u2013${state.index + 2} of ${total}` : `${state.index + 1} of ${total}`;
  const p = BOOK[state.index];
  banner.textContent = `Template: ${p.tpl}  \u00b7  Case: ${p.name}${p.d.finding ? "  \u00b7  data-finding: the page kit could not take this case (see the report)" : ""}`;
  banner.dataset.template = p.tpl;
  banner.dataset.caseName = p.name;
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
  const total = BOOK.length;
  const count = state.twoUp ? Math.min(2, total - state.index) : 1;
  const next = Math.max(0, Math.min(state.index + step * count, total - 1));
  if (next === state.index) return;
  state.index = next;
  render();
  if (document.documentElement.dataset.colour === "lead") setColour("lead");
}
function goTo(i) {
  state.index = Math.max(0, Math.min(i, BOOK.length - 1));
  render();
  if (document.documentElement.dataset.colour === "lead") setColour("lead");
}
function setTemplate(tpl) {
  const i = BOOK.findIndex((p) => p.tpl === tpl);
  if (i >= 0) goTo(i);
}

/* the template choice, one option for each template of §7.1, in the book's order */
const tplSelect = document.getElementById("tpl");
[...new Set(BOOK.map((p) => p.tpl))].forEach((tpl, i) => {
  const o = document.createElement("option");
  o.value = tpl;
  o.textContent = `${i + 1}. ${tpl}`;
  tplSelect.appendChild(o);
});
tplSelect.addEventListener("change", () => setTemplate(tplSelect.value));

/* ---------- reader view: a title looks like a title, and opens the whole text ---------- */
function openArticle(id) {
  const it = ITEMS[id];
  if (!it.body) return;
  lastFocus = document.activeElement;
  rsheet.innerHTML = `<p class="label">${esc(PAPER.name)}, ${esc(PAPER.date)}</p>
    <h1 class="h1" style="margin-top:10px">${esc(it.title)}</h1>
    ${it.deck ? `<p class="deck" style="margin-top:12px">${esc(it.deck)}</p>` : ""}
    <p class="byline" style="margin-top:12px">${credit(it, `, ${lengths(it)}`)}</p>
    <div class="body">${(it.body || []).map((b, i) => blockHTML(b, id, i).replace(/ data-block="[^"]*"/, "")).join("")}</div>`;
  rlabel.textContent = it.title;
  reader.hidden = false;
  reader.scrollTop = 0;
  document.getElementById("back").focus();
}
function closeReader() {
  reader.hidden = true;
  if (lastFocus && lastFocus.focus) lastFocus.focus();
}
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

/* =======================================================================================
   The checker's door, and what it would need to read from CHECK_EXPECT.
   check.mjs fixes its expectations for magazine.html and material.js: the 19 item ids,
   two presets of 2 and 8 features, one whole article of 19 blocks, three numbers, and two
   air pages per preset. None of those hold for a book of 47 single-page drawings.
   ======================================================================================= */
const passFeatures = (from, to) => {
  const ids = [];
  for (let i = from; i < Math.min(to, BOOK.length); i++) for (const x of PLAN[i]) if (!ids.includes(x.id)) ids.push(x.id);
  return ids.map((id) => ({ id, reasons: S.featureReasons[id] || [] }));
};
window.MATERIAL = Object.assign({}, S, {
  presets: {
    morning: { label: BOOK_NAME, features: passFeatures(0, 40) },
    weekend: { label: BOOK_NAME, features: passFeatures(40, BOOK.length) },
  },
});
const timed = Object.entries(ITEMS).filter(([, it]) => it.minutes);
const longest = timed.reduce((a, b) => (b[1].minutes > a[1].minutes ? b : a));
const shortest = timed.reduce((a, b) => (b[1].minutes < a[1].minutes ? b : a));
window.CHECK_EXPECT = {
  // what check.mjs needs, when it is asked to read a file other than magazine.html:
  presets: [
    { id: "morning", features: passFeatures(0, 40).length },
    { id: "weekend", features: passFeatures(40, BOOK.length).length },
  ],
  ids: POOL,
  whole: null, // no article runs across two pages in this book
  numbers: {
    longest: `${ITEMS[longest[0]].title}, ${longest[1].minutes} min`,
    shortest: `${ITEMS[shortest[0]].title}, ${shortest[1].minutes} min`,
    all: S.groups.map((g) => `${g.items.length} ${g.label.toLowerCase()}`).join(", "),
  },
  airPages: BOOK.filter((p) => p.tpl.startsWith("cover") || p.d.air).length,
  rundownPage: BOOK.findIndex((p) => Array.isArray(p.d.groups)) + 1,
  template: "the book's page order, one template at a time",
};

window.__mock = {
  go: (pass, index) => {
    const range = PAGE_RANGE[pass] || [0, BOOK.length];
    goTo((range[0] || 0) + (index || 0));
  },
  state,
  book: BOOK,
  plan: PLAN,
  printMode: (on) => {
    state.printing = !!on;
    state.index = 0;
    render();
  },
};
/* the numbers first, then the pages */
FEATURE_PAGE = readRefMap(BOOK.map((_, i) => drawPage(i)).join(""));
window.addEventListener("beforeprint", () => window.__mock.printMode(true));
window.addEventListener("afterprint", () => window.__mock.printMode(false));
setColour("house");
render();
