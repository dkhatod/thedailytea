/**
 * Sample editions for building the reader before the engine exists.
 *
 * Hand-written to the shape in `docs/schema.md` §3.4, with the optional media
 * and attribution fields the Reader draws. They stand in for what the read
 * endpoint will return once generation (#24) and full-text articles (ADR-0010)
 * land. Delete this file then. Times are America/New_York (EDT, UTC-4).
 *
 * The content is written for the page: stories in the same row are about the
 * same length so their columns end together, and every section holds a number
 * of stories that fills its rows (see `storySpans`).
 */
import contractEdition from "./fixtures/page-contract-edition-no1.json";
import compactBriefEdition from "./fixtures/compact-brief-edition.json";
import looksEdition from "./fixtures/looks-edition-no1.json";
import type {
  BodyBlock,
  Edition,
  EditionItem,
  FrozenLayout,
  Placement,
  Reason,
} from "../layout/types";

const REASONS: Reason[] = [
  { kind: "included", code: "matched_feed", params: {} },
  { kind: "included", code: "within_window", params: { window: "24h" } },
  { kind: "included", code: "unseen", params: {} },
  { kind: "included", code: "rank_newest", params: {} },
];

/** A body is written as plain strings (paragraphs) or as typed blocks. */
type SampleBody = Array<string | BodyBlock>;

function blocks(body: SampleBody): BodyBlock[] {
  return body.map((entry) =>
    typeof entry === "string"
      ? ({ kind: "paragraph", text: entry } as const)
      : entry,
  );
}

function item(
  sectionKey: string,
  position: number,
  type: string,
  title: string,
  source: string,
  publishedAt: string,
  {
    body,
    ...extra
  }: Omit<Partial<EditionItem>, "body"> & { body?: SampleBody } = {},
): EditionItem {
  return {
    sectionKey,
    position,
    type,
    title,
    url: `https://example.com/${sectionKey}/${position}`,
    publishedAt,
    source,
    reasons: REASONS,
    ...(body ? { body: blocks(body) } : {}),
    ...extra,
  };
}

const LAYOUT: FrozenLayout = {
  schema: 1,
  name: "Front page",
  sections: [
    { key: "front", title: "Front Page", span: 12, style: "lead" },
    { key: "writing", title: "Writing", span: 12, style: "grid" },
    { key: "watch", title: "Watch", span: 12, style: "grid" },
    { key: "games", title: "Games & Manga", span: 12, style: "grid" },
    { key: "style", title: "Style", span: 12, style: "grid" },
  ],
};

const demoItems: EditionItem[] = [
  // ---- Front Page: a lead across the page, then two stories of equal length.
  item(
    "front",
    0,
    "article",
    "Town approves Main Street bike corridor after two-year debate",
    "New River Dispatch",
    "2026-10-12T09:40:00Z",
    {
      platform: "RSS",
      byline: "Jordan Pike",
      summary:
        "Construction starts in March. Parking on two downtown blocks moves to a new lot behind the library, and the College Avenue bus stop shifts one block east.",
      pullQuote:
        "“This is the street people already ride on. Now it will be built for it.”",
      image: {
        alt: "Photo · Main Street, looking north",
        caption:
          "Main Street near the Lyric Theatre, where the protected lane will run. Photo via New River Dispatch.",
      },
      body: [
        "The Town Council voted 5–2 on Tuesday night to build a protected bike lane along a mile of Main Street, ending a debate that began with a resident petition in the fall of 2024. The vote followed nearly three hours of public comment, the longest session of the year.",
        "The design separates cyclists from traffic with a raised curb and removes 38 parking spaces between Roanoke Street and Prices Fork Road. Most of those spaces move to a 60-space lot the town is leasing behind the library, about a two-minute walk from the busiest part of the street.",
        "Supporters filled the chamber and overflowed into the hall. “This is the street people already ride on,” one council member said before casting her vote. “Now it will be built for it.” A high-school teacher told the council that half of her students cycle to school when the weather allows.",
        "Business owners on the 200 block remain split. Several asked to keep short-term loading zones, and the final plan adds two. Others feared a loss of walk-in trade during construction, which the town expects to last about four months, with one lane of traffic open throughout.",
        "The council also set aside money to measure the result. Automatic counters will log bicycle and vehicle traffic before, during and after construction, and the town has promised to publish the numbers each quarter. If the lane misses its targets within eighteen months, the plan calls for a public review.",
        "Construction is scheduled to begin in March, once the ground thaws, working from the north end toward the library. The town will hold two open houses in January, one in the evening and one on a Saturday morning, where residents can see the drawings and ask engineers questions in person.",
      ],
    },
  ),
  item(
    "front",
    1,
    "article",
    "Why I stopped writing every day",
    "The Long Margin",
    "2026-10-12T10:10:00Z",
    {
      platform: "Substack",
      byline: "Ana Ruiz",
      body: [
        "After four years of daily posts, Ana Ruiz now publishes one essay a week. She says the work is better for it, and that the readers who mattered stayed. The change began in a February when a post she was proud of drew fewer replies than a link she had written in ten minutes.",
        "Her advice is narrow: pick a number you can sustain for a year, not the number that feels ambitious on a Monday. Volume, she writes, is the cheapest thing a writer can offer, and the easiest to mistake for care.",
      ],
    },
  ),
  item(
    "front",
    2,
    "article",
    "The small database that quietly runs everything",
    "Open Source Weekly",
    "2026-10-12T09:15:00Z",
    {
      platform: "RSS",
      byline: "Priya Natarajan",
      body: [
        "An embedded database maintained by three people ships inside phones, browsers and aircraft. Its testing culture is the reason why. The suite simulates power loss in the middle of a write, corrupts files on purpose and runs out of memory at every allocation in turn.",
        "Every bug report becomes a permanent regression test before it is fixed. For small teams the lesson is modest: decide what must never break, and spend your testing budget there first.",
      ],
    },
  ),

  // ---- Writing: a longer feature across the page, then two essays of equal length.
  item(
    "writing",
    0,
    "article",
    "The case for owning fewer, better shirts",
    "Field Notes on Style",
    "2026-10-12T08:00:00Z",
    {
      platform: "Substack",
      byline: "Theo Banks",
      body: [
        "Theo Banks tracked a year of wearing the same six shirts, and what it did to his spending, his laundry and his mornings. The project started as a joke at a dinner party and became a spreadsheet by March.",
        "He spent less on clothes in the year than he had on a single jacket the year before. The laundry became one predictable load a week, and the morning decision disappeared. He had expected to be bored; instead he noticed he had been spending ten quiet minutes a day choosing between nearly identical options.",
        "The surprise was how much more he noticed fit and fabric once there were fewer shirts to compare. Collars that rolled, cuffs that frayed, seams that moved after a wash: all of it became visible because there was nowhere to hide it. He now buys one good shirt a year and retires the oldest.",
      ],
    },
  ),
  item(
    "writing",
    1,
    "article",
    "Write the sentence you would say out loud",
    "Plain Words",
    "2026-10-11T14:00:00Z",
    {
      platform: "Substack",
      byline: "Dana Okafor",
      body: [
        "Most openings begin by announcing that something is about to be said. “In this essay I want to explore…” “It is worth considering…” Delete the announcement and begin where the sentence you would say aloud begins.",
        { kind: "heading", level: 3, text: "The read-aloud test" },
        "Okafor’s test is simple: read the paragraph to a friend. Wherever you would skip a sentence out loud, skip it on the page too.",
        {
          kind: "list",
          ordered: false,
          items: [
            "Cut the announcement.",
            "Start at the second sentence.",
            "Keep one idea per paragraph.",
          ],
        },
        { kind: "quote", text: "If you would not say it, do not print it." },
        "The three examples she works through lose between a quarter and a third of their words and gain a clear voice for the first time.",
      ],
    },
  ),
  item(
    "writing",
    2,
    "article",
    "What a one-person software business looks like in year three",
    "Small Bets",
    "2026-10-11T12:00:00Z",
    {
      platform: "Substack",
      byline: "Marcus Lee",
      body: [
        "Marcus Lee lays out revenue, hours and the two features he regrets building after three years as a one-person software business. Revenue is steady and modest. The hours are fewer than his last job, but they arrive in unpredictable bursts that no calendar has tamed.",
        "Both regretted features were requested by a single loud customer. One took six weeks and is used by four people. His rule now is to build for the third person to ask, never the first, and to write down what he will not build before the request arrives.",
        "The best decision, he says, was raising prices once a year on a schedule. Nobody left, and it paid for the one hire he has made: a part-time support person who answers mail on the mornings he would otherwise lose.",
      ],
    },
  ),

  // ---- Watch: a feature video across the page, then three of equal length.
  item(
    "watch",
    0,
    "video",
    "Restoring a 1970s typewriter in one sitting",
    "Workbench Hour",
    "2026-10-12T07:00:00Z",
    {
      platform: "YouTube",
      byline: "Sam Ortiz",
      durationMinutes: 23,
      image: {
        alt: "Video · 23 min",
        caption:
          "The restorer works through the carriage, still in the first hour.",
      },
      body: [
        "A calm, start-to-finish repair: cleaning the typebars, replacing the ribbon spools and adjusting the escapement. The video runs twenty-three minutes with no cuts and no music, and the restorer speaks only when a step needs explaining.",
        "It ends with a test page typed in a single pass, the first the machine has produced in thirty years. The sound of the carriage return is left in on purpose.",
        "Viewers who want the parts list will find it in the description, along with the source of the replacement ribbon.",
      ],
    },
  ),
  item(
    "watch",
    1,
    "video",
    "How film editors build tension without music",
    "The Plot Desk",
    "2026-10-12T06:00:00Z",
    {
      platform: "YouTube",
      byline: "Hana Mori",
      durationMinutes: 14,
      image: { alt: "Video · 14 min" },
      body: [
        "Four scenes broken down cut by cut, showing how timing alone does the work that a score usually does. The editor argues that tension comes from withholding the cut a beat longer than expected, then releasing it before the audience relaxes.",
      ],
    },
  ),
  item(
    "watch",
    2,
    "video",
    "A walk through a working ceramics studio",
    "Kiln Notes",
    "2026-10-11T18:00:00Z",
    {
      platform: "YouTube",
      byline: "Ines Duarte",
      durationMinutes: 11,
      image: { alt: "Video · 11 min" },
      body: [
        "Eleven minutes inside a shared studio at the hour the kilns are loaded. Four potters explain how they schedule firings, why the glaze room is kept apart, and what goes wrong when a load is rushed.",
      ],
    },
  ),
  item(
    "watch",
    3,
    "video",
    "Why the oldest bridge in town still stands",
    "Civil Eyes",
    "2026-10-10T20:00:00Z",
    {
      platform: "YouTube",
      byline: "Walt Greaves",
      durationMinutes: 17,
      image: { alt: "Video · 17 min" },
      body: [
        "An engineer walks the span with a hammer and a notebook. The arches carry the load as intended; the surprise, he says, is the drainage, which was designed in 1911 and has not been improved on.",
      ],
    },
  ),

  // ---- Games & Manga: one story and a source notice make a pair.
  item(
    "games",
    0,
    "article",
    "This week's new chapters, in one list",
    "r/manga",
    "2026-10-12T08:12:00Z",
    {
      platform: "Reddit",
      byline: "Weekly release thread",
      body: [
        "Release notes for the series you follow, linked to official sources, with spoilers kept out of the summary. Four series released new chapters on Tuesday, two on Thursday, and one went on a scheduled break until the end of the month.",
        "Translators noted two delays and one change of publisher, which affects when the next collected volumes are expected. The thread also lists which releases are free to read for the first week.",
      ],
    },
  ),

  // ---- Style: three photographs with captions.
  item(
    "style",
    0,
    "photo",
    "Harajuku, Saturday afternoon. Long wool coat over wide trousers.",
    "Tokyo Fashion",
    "2026-10-11T06:00:00Z",
    { url: null, image: { alt: "Photo" } },
  ),
  item(
    "style",
    1,
    "photo",
    "Shibuya. Layered knit vest, pleated skirt and loafers.",
    "Tokyo Fashion",
    "2026-10-11T06:00:00Z",
    { url: null, image: { alt: "Photo" } },
  ),
  item(
    "style",
    2,
    "photo",
    "Omotesando. Workwear jacket, straight denim, white sneakers.",
    "Tokyo Fashion",
    "2026-10-11T06:00:00Z",
    { url: null, image: { alt: "Photo" } },
  ),
];

export const DEMO: Edition = {
  paperName: "flipersome's Daily Tea",
  number: 42,
  localDate: "2026-10-12",
  composedAt: "2026-10-12T10:02:00Z",
  timezone: "America/New_York",
  status: "ready",
  layout: LAYOUT,
  items: demoItems,
  notices: [
    {
      sectionKey: "games",
      source: "X/Twitter",
      lastSuccessfulAt: "2026-10-11T10:00:00Z",
    },
  ],
};

/** Nothing new: the same paper with every section empty. */
export const QUIET: Edition = {
  ...DEMO,
  number: 43,
  localDate: "2026-10-13",
  composedAt: "2026-10-13T10:02:00Z",
  items: [],
  notices: [],
};

/** A partial edition where only a lead and two essays had anything. */
export const LIMITED: Edition = {
  ...DEMO,
  number: 44,
  localDate: "2026-10-14",
  composedAt: "2026-10-14T10:02:00Z",
  status: "partial",
  items: [demoItems[0], demoItems[3], demoItems[4]],
  notices: [
    {
      sectionKey: "games",
      source: "X/Twitter",
      lastSuccessfulAt: "2026-10-11T10:00:00Z",
    },
  ],
};

/**
 * The same paper, placed on a page grid by hand.
 *
 * This is a sample for design review, not composer output: the real placements
 * come from `GET /v1/editions/{id}` once an edition is composed. It exists so the
 * reader's camera can be looked at without a running backend.
 */
const PLACED_PAGES = ["A1", "A2", "B1", "C1", "D1"];

export const PLACED: Edition = {
  ...DEMO,
  number: 45,
  pageCount: PLACED_PAGES.length,
  geometry: {
    page: "a4",
    columns: 12,
    gutterPx: 12,
    widthPx: 794,
    heightPx: 1123,
    contentWidthPx: 674,
    contentHeightPx: 987,
  },
  typeSpec: {
    family: "source-serif-4",
    weight: 400,
    sizePx: 17,
    leadingPx: 26,
    columnPx: 320,
  },
  items: demoItems.map((entry, index) => {
    const pageIndex = Math.min(PLACED_PAGES.length - 1, Math.floor(index / 3));
    const slot = index % 3;
    const wide = slot === 0;
    // Leave the running-head row clear on inner pages, and the masthead band
    // clear on A1, so the sample sheet reads like a composed page.
    // Rows are a budget, not a suggestion: the sheet does not clip, so a story
    // that prints past its span paints over the next one. Measured at the
    // fixture's own type sizes, a lead needs ~300 px (headline plus one
    // paragraph) and a brief ~120 px (headline), so the spans below are the
    // smallest that hold what each slot prints.
    const starts = pageIndex === 0 ? [6, 18, 28] : [1, 13, 23];
    const spans = [12, 10, 9];
    const rows = spans[slot];
    return {
      ...entry,
      // The reader only asks for marks when an item names its version, and the
      // notebook journey in `tests/notebook/` needs a mark to keep. One
      // item is enough: this is a printing fixture, not a library.
      // The notebook journey keeps this item's article, so it names the
      // stand-in API's town article (tests/fake-api.mjs).
      itemId: index === 0 ? "town-article" : entry.itemId,
      itemVersionId: index === 0 ? "11111111-1111-4111-8111-111111111111" : entry.itemVersionId,
      placement: {
        page: PLACED_PAGES[pageIndex],
        row: starts[slot],
        col: wide ? 0 : (slot - 1) * 6,
        colSpan: wide ? 12 : 6,
        rowSpan: rows,
        lines: rows,
        blockKey: wide ? "lead" : `block-${slot}`,
        role: "main",
        part: 1,
        parts: 1,
        blockStart: 0,
        // The lead prints one paragraph, a brief prints its headline alone:
        // that is what the row budget above pays for.
        blockEnd: wide ? 0 : -1,
        continuesOnPage: null,
        continuedFromPage: null,
      },
    };
  }),
};

/**
 * Edition No. 1, recomposed under the page contract (docs/page-contract.md):
 * one lead and two bounded briefs on A1, the lead's tail on A2. Generated from
 * the real edition's placements and item text by
 * `scripts/check_page_contract.py --recompose`; the JSON is data, not prose.
 */
// SAFETY: the recomposition fixture has Edition-shaped data; JSON imports
// widen discriminant literals. Reader and geometry tests exercise this snapshot.
export const CONTRACT_EDITION = contractEdition as unknown as Edition;

export const FIXTURES: Record<string, Edition> = {
  demo: DEMO,
  quiet: QUIET,
  limited: LIMITED,
  placed: PLACED,
  contract: CONTRACT_EDITION,
};

/**
 * A version-4 page plan produced by the real solver, then pinned here so the
 * browser geometry test runs without a backend. Numbers come from
 * `harness-local/scratch/gen_v4_fixture.py`; re-run it after changing the
 * measurement contract and paste the placements back.
 */
const COLUMNS_BODY: BodyBlock[] = [
  {
    kind: "paragraph",
    text: "The first place I like to hit up whenever I come back to New York is a little wetlands tucked beside the Howard Beach A station. ".repeat(
      3,
    ),
  },
  {
    kind: "image",
    url: "https://picsum.photos/seed/marsh/1200/675",
    alt: "Marsh at dawn",
  },
  {
    kind: "paragraph",
    text: "I saw these wetlands last week, when I returned to my native soil to see my parents, hang with some friends, and of course do unbeatable recon. ".repeat(
      4,
    ),
  },
  {
    kind: "image",
    url: "https://picsum.photos/seed/egret/600/750",
    alt: "A white egret",
  },
  {
    kind: "paragraph",
    text: "It is rare that you won't catch a white egret or two in the reeds, and if you stop to watch, their perfect stillness casts a spell. ".repeat(
      3,
    ),
  },
  {
    kind: "list",
    ordered: false,
    items: ["Sacred margins", "A clout-hungry ouroboros", "Stillness, briefly"],
  },
  {
    kind: "quote",
    text: "You won't catch a white egret or two in the reeds, and if you stop to watch, their perfect stillness casts a spell.",
  },
  {
    kind: "paragraph",
    text: "But New York is a place you go for motion. I witnessed one of the forms that can take when I joined a buddy as his plus-one for a private preview dinner at a buzzy new restaurant one night. ".repeat(
      4,
    ),
  },
  {
    kind: "paragraph",
    text: "The room was loud in the way that new rooms are: all hard surfaces, no soft edges, and a menu that reads like a press release. ".repeat(
      3,
    ),
  },
];

function place(
  page: string,
  row: number,
  col: number,
  colSpan: number,
  rowSpan: number,
  blockKey: string,
  role: string,
  part: number,
  parts: number,
  blockStart: number,
  blockEnd: number,
  continuesOnPage: string | null,
  continuedFromPage: string | null,
): Placement {
  return {
    page,
    row,
    col,
    colSpan,
    rowSpan,
    lines: rowSpan,
    blockKey,
    role,
    part,
    parts,
    blockStart,
    blockEnd,
    continuesOnPage,
    continuedFromPage,
  };
}

const COLUMNS_SUMMARY =
  "A walk through the wetlands beside the Howard Beach A station, and what the birds know about standing still.";

const COLUMNS_LAYOUT: FrozenLayout = {
  schema: 3,
  name: "Front page",
  sections: [
    {
      key: "front",
      title: "Front Page",
      span: 12,
      style: "lead",
      blocks: [
        { key: "lead", style: "lead" },
        { key: "rail", style: "brief" },
      ],
    },
    {
      key: "watch",
      title: "Watch",
      span: 12,
      style: "grid",
      blocks: [{ key: "watch", style: "panel" }],
    },
  ],
};

const COLUMNS_STORY: EditionItem = {
  sectionKey: "front",
  position: 0,
  type: "article",
  title: "On having zero motion",
  url: "https://example.test/zero-motion",
  publishedAt: "2026-10-20T05:00:00Z",
  source: "Blackbird Spyplane",
  body: COLUMNS_BODY,
  reasons: [],
  summary: COLUMNS_SUMMARY,
  byline: "By Jonah · Blackbird Spyplane",
  placement: place("A1", 10, 0, 8, 25, "lead", "main", 1, 2, 0, 1, "A2", null),
};
const COLUMNS_STORY_2: EditionItem = {
  ...COLUMNS_STORY,
  position: 1,
  placement: place("A2", 0, 0, 12, 37, "lead", "main", 2, 2, 2, 8, null, "A1"),
};

function clip(
  position: number,
  row: number,
  col: number,
  seed: string,
): EditionItem {
  return {
    sectionKey: "watch",
    position,
    type: "video",
    title: `Clip ${position}`,
    url: null,
    publishedAt: "2026-10-20T04:00:00Z",
    source: "YouTube",
    durationMinutes: 3,
    image: {
      url: `https://picsum.photos/seed/${seed}/640/360`,
      alt: "A still",
    },
    reasons: [],
    placement: place(
      "B1",
      row,
      col,
      4,
      5,
      "watch",
      "tile",
      1,
      1,
      0,
      0,
      null,
      null,
    ),
  };
}

/** A rail entry: one headline and one line, in the four columns beside the lead. */
function railBrief(
  position: number,
  row: number,
  rows: number,
  line: string,
): EditionItem {
  return {
    sectionKey: "front",
    position,
    type: "article",
    title: `Brief ${position - 1}`,
    url: null,
    publishedAt: "2026-10-20T03:00:00Z",
    source: "Spy Nation",
    body: [{ kind: "paragraph", text: line }],
    reasons: [],
    placement: place(
      "A1",
      row,
      8,
      4,
      rows,
      "rail",
      "main",
      1,
      1,
      0,
      0,
      null,
      null,
    ),
  };
}

export const COLUMNS: Edition = {
  ...DEMO,
  layout: COLUMNS_LAYOUT,
  composerVersion: "4",
  number: 1,
  pageCount: 3,
  items: [
    COLUMNS_STORY,
    COLUMNS_STORY_2,
    railBrief(
      2,
      10,
      6,
      "Wetlands beside the A station reopen after a year of dredging.",
    ),
    railBrief(3, 16, 6, "A bakery on Rockaway turns out its last rye at dawn."),
    railBrief(4, 22, 6, "The egret count is up eleven birds on last spring."),
    railBrief(5, 28, 5, "Ferries add a late boat for the summer schedule."),
    clip(6, 6, 0, "stage"),
    clip(7, 6, 4, "ridge"),
    clip(8, 6, 8, "street"),
  ],
};

FIXTURES.columns = COLUMNS;
// SAFETY: the backend fixture helper produces Edition-shaped JSON and a pytest
// regeneration check pins it; JSON imports widen body-kind and role literals.
FIXTURES.compact = compactBriefEdition as unknown as Edition;
// The composer's own output for one block of each new look (TASK-DK0093), so
// the browser calibration measures real placements rather than a hand page.
FIXTURES.looks = looksEdition as unknown as Edition;

/**
 * The columns edition under longer section names, so the index line is one row
 * too short for the lead token it carries (production-t5d, fourth defect).
 *
 * Two sections and a lead that runs A1 to A2, as `columns` has: the entries
 * with their letters fit one line of label type (77 characters), the lead token
 * (12 more) does not. Only the two titles differ, so the token is the variable.
 */
const LONG_TITLES: Record<string, string> = {
  front: "Metropolitan Desk and the Morning Report",
  watch: "Culture, Books and the Long Read",
};

export const WIDE_LINE: Edition = {
  ...COLUMNS,
  number: 8,
  layout: {
    ...COLUMNS_LAYOUT,
    sections: COLUMNS_LAYOUT.sections.map((section) => ({
      ...section,
      title: LONG_TITLES[section.key] ?? section.title,
    })),
  },
};

FIXTURES.wideline = WIDE_LINE;
