/**
 * Sample editions for building the reader before the engine exists.
 *
 * Hand-written to the shape in `docs/schema.md` §3.4, with the optional media
 * and attribution fields the Reader mockup draws. They stand in for what the
 * read endpoint will return once generation (#24) and the OpenAPI client land.
 * Delete this file then. Times are America/New_York (EDT, UTC-4).
 */
import type { Edition, EditionItem, FrozenLayout, Reason } from '../layout/types';

const REASONS: Reason[] = [
	{ kind: 'included', code: 'matched_feed', params: {} },
	{ kind: 'included', code: 'within_window', params: { window: '24h' } },
	{ kind: 'included', code: 'unseen', params: {} },
	{ kind: 'included', code: 'rank_newest', params: {} }
];

function item(
	sectionKey: string,
	position: number,
	type: string,
	title: string,
	source: string,
	publishedAt: string,
	extra: Partial<EditionItem> = {}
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
		...extra
	};
}

const LAYOUT: FrozenLayout = {
	schema: 1,
	name: 'Front page',
	sections: [
		{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
		{ key: 'writing', title: 'Writing', span: 12, style: 'grid' },
		{ key: 'watch', title: 'Watch', span: 12, style: 'grid' },
		{ key: 'games', title: 'Games & Manga', span: 12, style: 'grid' },
		{ key: 'style', title: 'Style', span: 12, style: 'grid' }
	]
};

const BODIES: Record<string, string[]> = {
 "front:0": ["The Town Council voted 5–2 on Tuesday night to build a protected bike lane along a mile of Main Street, ending a debate that began with a resident petition in the fall of 2024. The vote came after nearly three hours of public comment, the longest session of the year, and a final amendment that added two loading zones for businesses on the 200 block.", "The design separates cyclists from traffic with a raised curb and removes 38 parking spaces between Roanoke Street and Prices Fork Road. Most of those spaces move to a 60-space lot the town is leasing behind the library, about a two-minute walk from the busiest part of the street. The College Avenue bus stop shifts one block east to make room for a boarding island.", "Supporters filled the chamber for the vote and overflowed into the hall. “This is the street people already ride on,” one council member said before casting her vote. “Now it will be built for it.” Residents who spoke in favor described near misses at the Lyric Theatre crossing, and a high-school teacher said half of her students cycle to school when the weather allows.", "Business owners on the 200 block remain split. Several asked the council to keep short-term loading zones, and the final plan adds two. Others said they feared a loss of walk-in trade during construction, which the town expects to last about four months, with one lane of traffic open throughout. A merchants' group asked for a published construction calendar and a single point of contact at the town.", "The council also set aside money to measure the result. Automatic counters will log bicycle and vehicle traffic before, during and after construction, and the town has promised to publish the numbers each quarter. If the lane fails to meet agreed targets within eighteen months, the plan calls for a public review before any extension to the north side of town.", "Cost was the other sticking point. The project is budgeted at just under $1.4 million, roughly two-thirds of it from a state transportation grant that expires in June. Two council members who voted against it said they supported the lane in principle but worried about the town's share of maintenance, including snow removal on a narrower lane that plows cannot easily clear.", "Public works staff said they will buy a compact sweeper and plow attachment sized for the lane, a purchase already included in the budget. They described a trial last winter on a short test section, where crews cleared the lane in about the same time as a standard travel lane once the equipment was in place.", "Construction is scheduled to begin in March, once the ground thaws, working from the north end toward the library. The town will post notices ahead of each phase and will hold two open houses in January, one in the evening and one on a Saturday morning, where residents can see the drawings and ask engineers questions in person."],
 "front:1": ["After four years of daily posts, Ana Ruiz now publishes one essay a week. She says the work is better for it, and that the readers who mattered stayed. The change did not begin as a plan. It began in a February when a post she was proud of drew fewer replies than a throwaway link she had written in ten minutes.", "For a long time she had treated the schedule as the point. Writing every day felt like proof of seriousness, and the streak itself became a small identity. But the daily posts had begun to resemble each other: the same three-part shape, the same closing line, the same pace. She could feel the sentences going slack, she writes, the way a muscle does when it is only ever asked for one motion.", "Her first experiment was to skip a week, which she describes as unexpectedly frightening. Nothing happened. A handful of readers wrote to ask if she was well. Subscriptions dipped by a dozen and came back by the end of the month. The following week she wrote one long piece instead of five short ones and spent the better part of three days on it.", "That essay, about her grandmother's habit of mending the same coat for thirty years, remains the most read thing she has published. It was also the first piece that readers forwarded to people who did not subscribe. She notes the difference between being read and being passed along, and how rarely the first leads to the second when the output is constant.", "Ruiz is careful not to turn her experience into a rule. Some writers, she says, are at their best on a daily clock, and for them the discipline is the craft. Her advice is narrower: pick a number you can sustain for a year, not the number that feels ambitious on a Monday. Volume, she writes, is the cheapest thing a writer can offer, and also the easiest to mistake for care.", "She still keeps a daily notebook, which she does not publish. It has become the place where the small observations that used to be posts now wait, some for a day and some for months, until one turns out to be the seed of something longer. The newsletter is quieter, she says, and so is she."],
 "front:2": ["An embedded database maintained by three people ships inside phones, browsers and aircraft. Its testing culture is the reason why, and for small teams it is a more portable lesson than the technology itself.", "The project runs its test suite across more configurations than most operating systems ever see. It simulates power loss in the middle of a write, deliberately corrupts files, runs out of memory at every allocation in turn, and replays billions of random statements against a reference implementation. Every bug report, however small, becomes a permanent regression test before it is fixed.", "The maintainers describe this as a cost they accepted early. Because the database is embedded, a defect does not stay in one product; it ships inside every product that links it. A flaw found in a browser might be found next in a car's dashboard. That asymmetry, they say, changes what a reasonable amount of testing looks like.", "For a small team the useful move is smaller and more specific. Decide what must never break, and spend the testing budget there first. For the database it is the integrity of stored data. For a newsletter tool it might be that a subscriber never receives the same message twice. Naming the one catastrophic failure is, the maintainers suggest, most of the work.", "They are also unsentimental about coverage numbers. The suite is measured by branch coverage and by a separate count of mutation tests that check whether tests actually fail when the code is wrong. High coverage with weak assertions, one maintainer says, is a comfortable way of knowing nothing."],
 "writing:0": ["Theo Banks tracked a year of wearing the same six shirts, and what it did to his spending, his laundry and his mornings. The project started as a joke at a dinner party and became a spreadsheet by March.", "He spent less on clothes in the year than he had on a single jacket the year before. The laundry became one predictable load a week, and the morning decision disappeared. He had expected to be bored. Instead he noticed that he had been spending ten quiet minutes a day deciding between nearly identical options.", "The surprise was how much more he noticed fit and fabric once there were fewer shirts to compare. Collars that rolled, cuffs that frayed, seams that moved after a wash: all of it became visible because there was nowhere to hide it. By the autumn he could describe exactly what he wanted and what he would never buy again.", "He now buys one good shirt a year and retires the oldest. He is careful to say that this is not a philosophy, only a set of habits that happened to be cheap. The six shirts are not identical, he points out. They are simply the six he would choose again."],
 "writing:1": ["A short lesson on cutting throat-clearing from openings, with three before-and-after paragraphs taken from reader drafts. The pattern is common enough that Dana Okafor has given it a name: the announcement.", "Most openings begin by announcing that something is about to be said. “In this essay I want to explore…” “It is worth considering…” Delete the announcement and begin where the sentence you would say aloud begins. In nearly every draft she sees, the real first sentence is the second or third one on the page.", "Her test is simple: read the paragraph to a friend. Wherever you would skip a sentence out loud, skip it on the page too. The three examples she works through lose between a quarter and a third of their words and gain, she argues, a clear voice for the first time.", "She is not against warmth or setup. A reader sometimes needs a moment of context, and a good opening can supply one. The distinction she draws is between orientation, which tells the reader where they are, and throat-clearing, which tells them the writer is about to begin."],
 "front:3": [
  "Cooler, drier air holds less haze, so autumn views stretch farther. October skies look clearer than August ones for a simple physical reason.",
  "Warm air carries more water vapour, which swells the tiny particles that scatter light. As the air cools and dries, those particles shrink and the scattering drops.",
  "Visibility in the region averages about ten miles more in October than in August. The best days follow a cold front, when the wind clears what is left."
 ],
 "writing:2": [
  "Marcus Lee lays out revenue, hours and the two features he regrets building after three years as a one-person software business.",
  "Revenue is steady and modest. The hours are fewer than his last job, but they arrive in unpredictable bursts that no calendar tamed.",
  "The two regretted features were both requested by a single loud customer. His rule now: build for the third person to ask, not the first."
 ],
 "watch:0": [
  "A calm, start-to-finish repair: cleaning the typebars, replacing the ribbon spools and adjusting the escapement.",
  "The video runs twenty-three minutes with no cuts and no music. The restorer narrates only when a step needs explaining.",
  "It ends with a test page typed in a single pass, the first the machine has produced in thirty years."
 ],
 "watch:1": [
  "Four scenes broken down cut by cut, showing how timing alone does the work that a score usually does.",
  "The editor argues that tension comes from withholding the cut a beat longer than the audience expects, then releasing it before they relax.",
  "Each scene is shown twice: once as released, and once with the cut points moved by half a second."
 ],
 "games:0": [
  "This week's release notes for the series you follow, linked to official sources, with spoilers kept out of the summary.",
  "Four series released new chapters on Tuesday, two on Thursday, and one went on a scheduled break until the end of the month.",
  "Translators noted two delays and one change of publisher, which affects when volume releases are expected."
 ],
 "games:1": [
  "Short, finishable games under ten hours each, with two under a couple of hours of play.",
  "The list leans toward quiet puzzle and exploration games, all available on handheld hardware, all without live-service hooks.",
  "The reviewer's pick for a rainy afternoon is the shortest: a hand-drawn mystery that fits in a single sitting."
 ]
};

const baseItems: EditionItem[] = [
	item(
		'front',
		0,
		'article',
		'Town approves Main Street bike corridor after two-year debate',
		'New River Dispatch',
		'2026-10-12T09:40:00Z',
		{
			platform: 'RSS',
			byline: 'Jordan Pike',
			pullQuote: '“This is the street people already ride on. Now it will be built for it.”',
			summary:
				'Construction starts in March. Parking on two downtown blocks moves to a new lot behind the library, and the College Avenue bus stop shifts one block east.',
			image: {
				alt: 'Photo · Main Street, looking north',
				caption:
					'Main Street near the Lyric Theatre, where the protected lane will run. Photo via New River Dispatch.'
			},
			body: [
				'The Town Council voted 5–2 on Tuesday night to build a protected bike lane along a mile of Main Street, ending a debate that began with a resident petition in the fall of 2024.',
				'The design separates cyclists from traffic with a raised curb and removes 38 parking spaces between Roanoke Street and Prices Fork Road. Most of those spaces move to a 60-space lot the town is leasing behind the library.',
				'Supporters filled the chamber for the vote. “This is the street people already ride on,” one council member said. “Now it will be built for it.”',
				'Business owners on the 200 block remain split. Several asked to keep loading zones, and the final plan adds two. The work is expected to take about four months, with one lane of traffic open throughout.'
			]
		}
	),
	item('front', 1, 'article', 'Why I stopped writing every day', 'The Long Margin', '2026-10-12T10:10:00Z', {
		platform: 'Substack',
		byline: 'Ana Ruiz',
		summary:
			'After four years of daily posts, Ruiz moved to one essay a week. She says the writing got better and the readers stayed. A short, honest piece on trading volume for depth.'
	}),
	item(
		'front',
		2,
		'article',
		'The small database that quietly runs everything',
		'Open Source Weekly',
		'2026-10-12T09:15:00Z',
		{
			platform: 'RSS',
			byline: 'Priya Natarajan',
			summary:
				'Why an embedded database maintained by three people ships inside phones, browsers and planes, and what its testing culture can teach a small team.'
		}
	),
	item(
		'front',
		3,
		'article',
		'Why October skies look clearer than August ones',
		'Weekly Science Notes',
		'2026-10-12T01:30:00Z',
		{
			platform: 'RSS',
			byline: 'Mei Tanaka',
			summary:
				'Cooler, drier air holds less haze, so autumn views stretch farther. A two-minute explainer with a chart of visibility by month.'
		}
	),
	item(
		'writing',
		0,
		'article',
		'The case for owning fewer, better shirts',
		'Field Notes on Style',
		'2026-10-12T08:00:00Z',
		{
			platform: 'Substack',
			byline: 'Theo Banks',
			summary:
				'Banks tracks a year of wearing the same six shirts and what it did to his spending, his laundry and his mornings.'
		}
	),
	item(
		'writing',
		1,
		'article',
		'Write the sentence you would say out loud',
		'Plain Words',
		'2026-10-11T14:00:00Z',
		{
			platform: 'Substack',
			byline: 'Dana Okafor',
			summary:
				'A short lesson on cutting throat-clearing from openings, with three before-and-after paragraphs from reader drafts.'
		}
	),
	item(
		'writing',
		2,
		'article',
		'What a one-person software business looks like in year three',
		'Small Bets',
		'2026-10-11T12:00:00Z',
		{
			platform: 'Substack',
			byline: 'Marcus Lee',
			summary: 'Revenue, hours and the two features he regrets building, laid out plainly.'
		}
	),
	item(
		'watch',
		0,
		'video',
		'Restoring a 1970s typewriter in one sitting',
		'Workbench Hour',
		'2026-10-12T07:00:00Z',
		{
			platform: 'YouTube',
			byline: 'Sam Ortiz',
			durationMinutes: 23,
			summary:
				'A calm, start-to-finish repair: cleaning the typebars, replacing the ribbon spools and adjusting the escapement.',
			image: { alt: 'Video · 23 min' }
		}
	),
	item(
		'watch',
		1,
		'video',
		'How film editors build tension without music',
		'The Plot Desk',
		'2026-10-12T06:00:00Z',
		{
			platform: 'YouTube',
			byline: 'Hana Mori',
			durationMinutes: 14,
			summary: 'Four scenes broken down cut by cut, showing how timing alone does the work.',
			image: { alt: 'Video · 14 min' }
		}
	),
	item(
		'games',
		0,
		'article',
		"This week's new chapters, in one list",
		'r/manga',
		'2026-10-12T08:12:00Z',
		{
			platform: 'Reddit',
			byline: 'Weekly release thread',
			summary:
				'Release notes for the series you follow, linked to official sources. Spoilers are kept out of the summary.'
		}
	),
	item('games', 1, 'video', 'Five small games worth your weekend', 'Indie Corner', '2026-10-12T07:00:00Z', {
		platform: 'YouTube',
		byline: 'Lee Park',
		summary: 'Short, finishable games under ten hours each, with two under a couple of hours of play.'
	}),
	item(
		'style',
		0,
		'photo',
		'Harajuku, Saturday afternoon. Long wool coat over wide trousers.',
		'Tokyo Fashion',
		'2026-10-11T06:00:00Z',
		{ url: null, image: { alt: 'Photo' } }
	),
	item(
		'style',
		1,
		'photo',
		'Shibuya. Layered knit vest, pleated skirt and loafers.',
		'Tokyo Fashion',
		'2026-10-11T06:00:00Z',
		{ url: null, image: { alt: 'Photo' } }
	),
	item(
		'style',
		2,
		'photo',
		'Omotesando. Workwear jacket, straight denim, white sneakers.',
		'Tokyo Fashion',
		'2026-10-11T06:00:00Z',
		{ url: null, image: { alt: 'Photo' } }
	),
	item(
		'style',
		3,
		'photo',
		'Daikanyama. Oversized shirt, cropped trousers, canvas tote.',
		'Tokyo Fashion',
		'2026-10-11T06:00:00Z',
		{ url: null, image: { alt: 'Photo' } }
	)
];

/** Every story carries its full text, as the panelled page is meant to be read in place. */
const demoItems: EditionItem[] = baseItems.map((entry) => {
	const body = BODIES[`${entry.sectionKey}:${entry.position}`];
	return body ? { ...entry, body } : entry;
});

export const DEMO: Edition = {
	paperName: "flipersome's Daily Tea",
	number: 42,
	localDate: '2026-10-12',
	composedAt: '2026-10-12T10:02:00Z',
	timezone: 'America/New_York',
	status: 'ready',
	layout: LAYOUT,
	items: demoItems,
	notices: [{ sectionKey: 'games', source: 'X/Twitter', lastSuccessfulAt: '2026-10-11T10:00:00Z' }]
};

/** Nothing new: the same paper with every section empty. */
export const QUIET: Edition = {
	...DEMO,
	number: 43,
	localDate: '2026-10-13',
	composedAt: '2026-10-13T10:02:00Z',
	items: [],
	notices: []
};

/** A partial edition where only two sections had anything. */
export const LIMITED: Edition = {
	...DEMO,
	number: 44,
	localDate: '2026-10-14',
	composedAt: '2026-10-14T10:02:00Z',
	status: 'partial',
	items: [
		demoItems[0],
		demoItems[4],
		demoItems[5]
	],
	notices: [{ sectionKey: 'games', source: 'X/Twitter', lastSuccessfulAt: '2026-10-11T10:00:00Z' }]
};

export const FIXTURES: Record<string, Edition> = { demo: DEMO, quiet: QUIET, limited: LIMITED };
