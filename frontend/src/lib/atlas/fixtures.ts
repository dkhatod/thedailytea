/**
 * Invented but honest evidence for designing an Atlas.
 *
 * A fixture is a year of a paper, generated from a seed: the same seed gives
 * the same year, so a picture is reproducible. It deliberately contains the
 * awkward truths a real paper has (docs/data-model.md): a source that went
 * quiet, one that was unfollowed and refollowed (its link date lies about when
 * it started printing), one unfiled, a three-week pause with no editions, and
 * the blue-house story the product direction uses to test a retrospective.
 *
 * Nothing here talks to the network. The loader falls back to it when a paper
 * has no readable history, and the stress sets exercise empty and enormous
 * papers.
 */
import { rng } from './hash';
import type {
	Appearance, EditionRecord, Evidence, Highlight, NoteRecord, Reason, Shelf, SourceRecord, Suggestion
} from './types';

export { rng };
export type FixtureName = 'rich' | 'day-one' | 'first' | 'twelve' | 'messy';
export const FIXTURE_NAMES: readonly FixtureName[] = ['rich', 'day-one', 'first', 'twelve', 'messy'];

const DAY = 86_400_000;
const iso = (ms: number) => new Date(ms).toISOString().slice(0, 10);
const at = (date: string) => Date.parse(`${date}T00:00:00Z`);

// ───────────────────────────── the world of the rich fixture ─────────────────────────────

const SHELVES: Shelf[] = [
	{ id: 'technology', name: 'Technology', desk: 'technology', hue: 'indigo' },
	{ id: 'business', name: 'Business', desk: 'business', hue: 'gold' },
	{ id: 'watching', name: 'Watching', desk: 'watching', hue: 'plum' },
	{ id: 'quiet-houses', name: 'Quiet houses', hue: 'sencha' },
	{ id: 'listening', name: 'Listening', desk: 'listening', hue: 'persimmon' },
	{ id: 'long-reads', name: 'Long reads', desk: 'long_reads', hue: 'hojicha' },
	{ id: 'anime', name: 'Anime', desk: 'anime', hue: 'aubergine' },
	{ id: 'practical', name: 'Practical', desk: 'practical', hue: 'matcha' },
	{ id: 'notice', name: 'People who notice things I miss', hue: 'sky' },
	{ id: 'world', name: 'World', desk: 'world', hue: 'slate' }
];

interface SourceSpec {
	id: string; name: string; shelf: string | null; kind: SourceRecord['kind'];
	join: string; stop?: string; cadence: number; priority?: SourceRecord['priority'];
	authors: string[]; themes: string[]; places: string[]; style: keyof typeof TITLES;
	linked?: string; health?: SourceRecord['health']; pictures?: number;
}

const SOURCES: SourceSpec[] = [
	{ id: 's-wire-tech', name: 'Wire Tech', shelf: 'technology', kind: 'news', join: '2026-01-05', cadence: 0.9, priority: 4, authors: ['Dana Whitlock', 'Priyanka Rao'], themes: ['jensen-huang', 'nvidia', 'open-weights', 'battery-chemistry', 'keyboards'], places: ['Santa Clara', 'Taipei', 'Shenzhen'], style: 'news', pictures: 0.5 },
	{ id: 's-the-margin', name: 'The Margin', shelf: 'business', kind: 'newsletter', join: '2026-01-05', cadence: 0.55, priority: 3, authors: ['Mina Okafor', 'Eli Brandt'], themes: ['jensen-huang', 'nvidia', 'supply-chains', 'tokyo'], places: ['New York', 'Taipei', 'Tokyo'], style: 'brief', pictures: 0.1 },
	{ id: 's-harbor-post', name: 'Harbor Post', shelf: 'world', kind: 'news', join: '2026-01-05', cadence: 0.8, priority: 3, authors: ['Staff'], themes: ['tokyo', 'lisbon', 'shinkansen', 'supply-chains'], places: ['Tokyo', 'Lisbon', 'Cairo', 'Busan'], style: 'news', pictures: 0.45 },
	{ id: 's-frame-rate', name: 'Frame by Frame', shelf: 'watching', kind: 'video', join: '2026-01-19', cadence: 0.35, priority: 4, authors: ['Tomás Reyes'], themes: ['ozu', 'miyazaki', 'tadao-ando', 'tokyo', 'varda'], places: ['Tokyo', 'Kyoto', 'Paris'], style: 'essay', pictures: 0.9 },
	{ id: 's-kitchen-table', name: 'Kitchen Table Notes', shelf: 'practical', kind: 'newsletter', join: '2026-02-02', stop: '2026-07-14', cadence: 0.3, priority: 2, authors: ['Odile Fenn'], themes: ['sourdough', 'ceramics', 'tea-ceremony'], places: ['Lyon', 'Kyoto'], style: 'howto', health: 'quiet', pictures: 0.7 },
	{ id: 's-keynote-notes', name: 'Keynote Notes', shelf: 'technology', kind: 'video', join: '2026-02-16', cadence: 0.25, priority: 3, authors: ['Sam Idowu'], themes: ['jensen-huang', 'nvidia', 'open-weights', 'keyboards'], places: ['Santa Clara', 'Taipei'], style: 'essay', pictures: 0.8 },
	{ id: 's-anime-weekly', name: 'Anime Weekly', shelf: 'anime', kind: 'listing', join: '2026-02-23', cadence: 0.55, priority: 3, authors: ['Staff'], themes: ['miyazaki', 'ghibli', 'satoshi-kon', 'tokyo'], places: ['Tokyo', 'Koganei'], style: 'listing', pictures: 0.95 },
	{ id: 's-longform-weekly', name: 'Longform Weekly', shelf: 'long-reads', kind: 'newsletter', join: '2026-03-02', cadence: 0.3, priority: 4, authors: ['Mina Okafor', 'Ruth Calloway', 'Ivo Lindqvist'], themes: ['jensen-huang', 'tadao-ando', 'wabi-sabi', 'shinkansen', 'ghibli', 'typography'], places: ['Osaka', 'Tokyo', 'Santa Clara'], style: 'long', linked: '2026-10-03', pictures: 0.6 },
	{ id: 's-slow-cities', name: 'Slow Cities', shelf: 'long-reads', kind: 'feed', join: '2026-03-16', cadence: 0.2, priority: 3, authors: ['Ruth Calloway'], themes: ['lisbon', 'tadao-ando', 'brutalism', 'shinkansen', 'kyoto'], places: ['Lisbon', 'Osaka', 'Kyoto', 'Rotterdam'], style: 'long', pictures: 0.55 },
	{ id: 's-the-wire', name: 'The Wire', shelf: null, kind: 'news', join: '2026-03-23', cadence: 0.5, priority: 2, authors: ['Staff'], themes: ['supply-chains', 'tokyo', 'lisbon'], places: ['Cairo', 'Busan', 'Tokyo'], style: 'news', pictures: 0.3 },
	{ id: 's-fermata', name: 'Fermata', shelf: 'listening', kind: 'podcast', join: '2026-03-30', cadence: 0.22, priority: 3, authors: ['Ayo Bright'], themes: ['jazz-kissa', 'tokyo', 'ozu', 'tea-ceremony'], places: ['Tokyo', 'Lisbon', 'New Orleans'], style: 'episode', pictures: 0.5 },
	{ id: 's-paper-cuts', name: 'Paper Cuts', shelf: 'notice', kind: 'feed', join: '2026-04-06', cadence: 0.3, priority: 3, authors: ['Ivo Lindqvist'], themes: ['typography', 'wabi-sabi', 'keyboards', 'varda'], places: ['Zurich', 'Kyoto'], style: 'essay', pictures: 0.7 },
	{ id: 's-reel-studies', name: 'Reel Studies', shelf: 'notice', kind: 'video', join: '2026-04-20', cadence: 0.18, priority: 3, authors: ['Tomás Reyes', 'Hana Sato'], themes: ['ozu', 'varda', 'satoshi-kon', 'tadao-ando'], places: ['Paris', 'Tokyo'], style: 'essay', pictures: 0.9 },
	{ id: 's-open-hand', name: 'Open Hand Ceramics', shelf: 'practical', kind: 'video', join: '2026-05-04', cadence: 0.18, priority: 2, authors: ['Odile Fenn'], themes: ['ceramics', 'wabi-sabi', 'tea-ceremony'], places: ['Kyoto', 'Lyon'], style: 'howto', pictures: 0.9 },
	{ id: 's-sketch-lines', name: 'Sketch Lines', shelf: 'notice', kind: 'feed', join: '2026-05-18', cadence: 0.22, priority: 2, authors: ['Hana Sato'], themes: ['typography', 'tadao-ando', 'brutalism'], places: ['Zurich', 'Rotterdam'], style: 'essay', pictures: 0.8 },
	{ id: 's-quiet-houses', name: 'Quiet Houses Journal', shelf: 'quiet-houses', kind: 'feed', join: '2026-06-09', cadence: 0.45, priority: 5, authors: ['Kenji Arai', 'Hana Sato'], themes: ['tadao-ando', 'kengo-kuma', 'brutalism', 'wabi-sabi', 'kyoto'], places: ['Osaka', 'Kyoto', 'Rotterdam', 'Tokyo'], style: 'long', linked: '2026-06-08', pictures: 0.95 },
	{ id: 's-concrete-letters', name: 'Concrete Letters', shelf: 'quiet-houses', kind: 'newsletter', join: '2026-06-22', cadence: 0.3, priority: 3, authors: ['Kenji Arai'], themes: ['brutalism', 'tadao-ando', 'rotterdam'], places: ['Rotterdam', 'Osaka'], style: 'essay', pictures: 0.7 },
	{ id: 's-ghibli-hours', name: 'Ghibli Hours', shelf: 'listening', kind: 'podcast', join: '2026-06-29', cadence: 0.16, priority: 3, authors: ['Ayo Bright', 'Hana Sato'], themes: ['ghibli', 'miyazaki', 'tokyo', 'wabi-sabi'], places: ['Tokyo', 'Koganei'], style: 'episode', pictures: 0.6 },
	{ id: 's-tokyo-houses', name: 'Tokyo Houses', shelf: 'quiet-houses', kind: 'video', join: '2026-07-13', cadence: 0.25, priority: 4, authors: ['Kenji Arai'], themes: ['tokyo', 'kengo-kuma', 'wabi-sabi', 'ozu'], places: ['Tokyo', 'Kyoto'], style: 'essay', pictures: 0.95 },
	{ id: 's-rail-gazette', name: 'Rail Gazette', shelf: 'world', kind: 'feed', join: '2026-04-13', stop: '2026-09-12', cadence: 0.2, priority: 2, authors: ['Staff'], themes: ['shinkansen', 'supply-chains', 'lisbon'], places: ['Tokyo', 'Osaka', 'Lisbon'], style: 'news', health: 'failing', pictures: 0.4 },
	{ id: 's-night-kitchen', name: 'Night Kitchen', shelf: 'practical', kind: 'podcast', join: '2026-08-31', cadence: 0.14, priority: 2, authors: ['Odile Fenn', 'Ayo Bright'], themes: ['sourdough', 'jazz-kissa', 'tea-ceremony'], places: ['Lyon', 'Tokyo'], style: 'episode', pictures: 0.4 },
	{ id: 's-open-weights', name: 'Open Weights Daily', shelf: 'technology', kind: 'feed', join: '2026-09-07', cadence: 0.6, priority: 3, authors: ['Priyanka Rao', 'Sam Idowu'], themes: ['open-weights', 'nvidia', 'jensen-huang', 'keyboards'], places: ['Santa Clara', 'Shenzhen'], style: 'news', pictures: 0.15 },
	{ id: 's-tea-hours', name: 'Tea Hours', shelf: 'listening', kind: 'podcast', join: '2026-09-21', cadence: 0.14, priority: 3, authors: ['Ayo Bright'], themes: ['tea-ceremony', 'wabi-sabi', 'ceramics', 'kyoto'], places: ['Kyoto', 'Uji'], style: 'episode', pictures: 0.6 },
	{ id: 's-city-of-clay', name: 'City of Clay', shelf: 'long-reads', kind: 'feed', join: '2026-10-05', cadence: 0.14, priority: 3, authors: ['Ruth Calloway'], themes: ['ceramics', 'brutalism', 'kyoto', 'tadao-ando'], places: ['Kyoto', 'Rotterdam'], style: 'long', pictures: 0.5 },
	{ id: 's-late-reviews', name: 'Late Reviews', shelf: 'watching', kind: 'feed', join: '2026-10-19', cadence: 0.26, priority: 3, authors: ['Tomás Reyes'], themes: ['ozu', 'miyazaki', 'satoshi-kon', 'ghibli'], places: ['Tokyo', 'Paris'], style: 'essay', pictures: 0.8 }
];

/** Things sources talk about. People and ideas, each with a plain label. */
const THINGS: Record<string, { label: string; kind: 'person' | 'idea' | 'place'; subject: string }> = {
	'jensen-huang': { label: 'Jensen Huang', kind: 'person', subject: 'portrait' },
	nvidia: { label: 'Nvidia', kind: 'idea', subject: 'chip' },
	'open-weights': { label: 'open weights', kind: 'idea', subject: 'screen' },
	'battery-chemistry': { label: 'battery chemistry', kind: 'idea', subject: 'cell' },
	keyboards: { label: 'mechanical keyboards', kind: 'idea', subject: 'keys' },
	'supply-chains': { label: 'supply chains', kind: 'idea', subject: 'ship' },
	tokyo: { label: 'Tokyo', kind: 'place', subject: 'street' },
	lisbon: { label: 'Lisbon', kind: 'place', subject: 'tram' },
	kyoto: { label: 'Kyoto', kind: 'place', subject: 'temple' },
	rotterdam: { label: 'Rotterdam', kind: 'place', subject: 'bridge' },
	shinkansen: { label: 'the Shinkansen', kind: 'idea', subject: 'train' },
	ozu: { label: 'Ozu', kind: 'person', subject: 'frame' },
	miyazaki: { label: 'Miyazaki', kind: 'person', subject: 'cloud' },
	ghibli: { label: 'Studio Ghibli', kind: 'idea', subject: 'cloud' },
	'satoshi-kon': { label: 'Satoshi Kon', kind: 'person', subject: 'frame' },
	varda: { label: 'Agnès Varda', kind: 'person', subject: 'frame' },
	'tadao-ando': { label: 'Tadao Ando', kind: 'person', subject: 'house' },
	'kengo-kuma': { label: 'Kengo Kuma', kind: 'person', subject: 'house' },
	brutalism: { label: 'brutalism', kind: 'idea', subject: 'concrete' },
	'wabi-sabi': { label: 'wabi-sabi', kind: 'idea', subject: 'bowl' },
	ceramics: { label: 'ceramics', kind: 'idea', subject: 'bowl' },
	'tea-ceremony': { label: 'the tea ceremony', kind: 'idea', subject: 'cup' },
	sourdough: { label: 'sourdough', kind: 'idea', subject: 'loaf' },
	'jazz-kissa': { label: 'jazz kissa', kind: 'idea', subject: 'record' },
	typography: { label: 'typography', kind: 'idea', subject: 'letters' }
};

const TONES = ['#c9a77a', '#8a9a6a', '#4a5a7a', '#b86a55', '#d9c7a1', '#7a6a8a', '#6f9a8c', '#a07a52'];

const TITLES = {
	news: [
		'{A} and {B}: what the quarter showed', 'Reporting from {P}: {A}, in detail', 'The {A} question is back', 'Why {A} keeps coming up in {P}',
		'What changed for {A} this week', 'A closer look at {A} and {B}', 'Notes from {P} on {A}'
	],
	brief: ['{A}, in five numbers', 'The week in {A} and {B}', 'What {A} means for {B}', 'Still unsettled: {A}', 'On {A}, one more time'],
	essay: [
		'Looking at {A}, slowly', 'What {A} tells us about {B}', 'Watching {A} again', '{A} and the problem of {B}', 'A short history of {A} in {P}',
		'Why {A} never needed {B}', 'Three scenes about {A}'
	],
	long: [
		'The last year of {A}', 'Walking {P} with {A} in mind', 'A long afternoon with {A}', '{A}, {B}, and the thing neither could name', 'What {P} taught me about {A}',
		'The case for {A}, made patiently'
	],
	howto: ['A gentler way into {A}', '{A}, step by step', 'What {A} taught my hands', 'Mistakes beginners make with {A}'],
	episode: ['Episode: {A}, with a guest from {P}', '{A}, {B}, and the room it happens in', 'On {A}: a conversation', 'Late night, thinking about {A}'],
	listing: ['New this week: {A} on screen', '{A}: a restored cut', 'Where to see {A} now', 'Scheduled: a {A} special from {P}']
} as const;

const SUMMARY = ['A close read.', 'Reported from the ground.', 'Longer than it looks.', 'Worth saving.', 'Short and sharp.'];

const fill = (tmpl: string, a: string, b: string, p: string) => {
	const out = tmpl.replace('{A}', a).replace('{B}', b).replace('{P}', p);
	return out[0].toUpperCase() + out.slice(1);
};

function pick<T>(r: () => number, xs: readonly T[]): T {
	return xs[Math.floor(r() * xs.length)];
}

// ───────────────────────────── generator ─────────────────────────────

function printed(r: () => number, spec: SourceSpec, editionNumber: number, date: string, n: number): Appearance {
	const a = pick(r, spec.themes);
	let b = pick(r, spec.themes);
	if (b === a) b = pick(r, Object.keys(THINGS));
	const place = pick(r, spec.places);
	const A = THINGS[a].label;
	const B = THINGS[b].label;
	const title = fill(pick(r, TITLES[spec.style]), A, B, place);
	const author = spec.authors[0] === 'Staff' ? null : pick(r, spec.authors);
	const wantsPicture = r() < (spec.pictures ?? 0.3);
	const reasons: Reason[] = [];
	if ((spec.priority ?? 3) >= 4 && r() < 0.5) reasons.push({ kind: 'priority', code: 'high_priority_source', params: { priority: spec.priority ?? 4 } });
	else reasons.push({ kind: 'qualified', code: 'in_scope_new_piece', params: {} });
	return {
		id: `a-${editionNumber}-${n}`,
		itemId: `i-${spec.id}-${editionNumber}-${n}`,
		editionNumber,
		date,
		sourceId: spec.id,
		sectionKey: spec.shelf === null ? 'news' : (SHELVES.find((s) => s.id === spec.shelf)?.desk ?? 'more'),
		title,
		author,
		place,
		summary: pick(r, SUMMARY),
		url: `https://example.org/${spec.id}/${editionNumber}-${n}`,
		picture: wantsPicture ? { subject: THINGS[a].subject, tone: pick(r, TONES) } : null,
		// A source states its ideas (not its people or places) about two times in three.
		topics: [a, b].filter((k) => THINGS[k].kind === 'idea' && r() < 0.66).map((k) => THINGS[k].label.replace(/^the /, '')),
		reasons
	};
}

export function richEvidence(): Evidence {
	const r = rng(20261212);
	const start = at('2026-01-05');
	const now = '2026-12-12';
	const pause = [at('2026-08-03'), at('2026-08-23')];
	const editions: EditionRecord[] = [];
	const appearances: Appearance[] = [];
	let number = 0;
	for (let t = start; t <= at(now); t += DAY) {
		const dow = new Date(t).getUTCDay();
		if (dow === 0) continue; // Mon to Sat
		if (t >= pause[0] && t <= pause[1]) continue; // a paper paused for three weeks
		number += 1;
		const date = iso(t);
		const live = SOURCES.filter((s) => at(s.join) <= t && (!s.stop || t <= at(s.stop)));
		let n = 0;
		const todays: Appearance[] = [];
		for (const spec of live) {
			// The first day a source joins, it always prints once.
			const first = at(spec.join) === t;
			if (!first && r() > spec.cadence) continue;
			todays.push(printed(r, spec, number, date, n++));
		}
		todays.sort((x, y) => (y.reasons[0]?.code === 'high_priority_source' ? 1 : 0) - (x.reasons[0]?.code === 'high_priority_source' ? 1 : 0));
		const kept = todays.slice(0, 14);
		appearances.push(...kept);
		editions.push({ number, date, itemCount: kept.length });
	}

	// The blue-house story the product direction uses to test a retrospective.
	const house = appearances.find((a) => a.sourceId === 's-frame-rate' && a.date >= '2026-05-12');
	if (house) {
		house.title = 'The blue house in Ozu’s late films';
		house.picture = { subject: 'house', tone: '#4a5a7a' };
	}
	const journal = appearances.find((a) => a.sourceId === 's-quiet-houses' && a.date >= '2026-10-01');
	const highlights: Highlight[] = [];
	if (house) {
		highlights.push({
			id: 'h-blue-house', appearanceId: house.id, itemTitle: house.title, sourceId: house.sourceId, date: '2026-05-14', colour: 'sky',
			quote: 'The house is blue because the street around it has forgotten how to be.', note: null
		});
	}
	const spread = [
		['s-wire-tech', '2026-02-20', 'amber', 'A chip is a decision about what to ignore.'],
		['s-longform-weekly', '2026-04-09', 'rose', 'He said it was never about the machine.'],
		['s-paper-cuts', '2026-05-27', 'sage', 'Every typeface is an argument about reading.'],
		['s-quiet-houses', '2026-06-20', 'sage', 'Concrete remembers the hands that poured it.'],
		['s-fermata', '2026-07-02', 'amber', 'The room is the fourth instrument.'],
		['s-tokyo-houses', '2026-09-14', 'sky', 'Small houses leave room for the weather.'],
		['s-reel-studies', '2026-10-08', 'rose', 'She filmed the doorway, not the family.']
	] as const;
	for (const [sourceId, date, colour, quote] of spread) {
		const a = appearances.find((x) => x.sourceId === sourceId && x.date >= date);
		if (a) highlights.push({ id: `h-${highlights.length}`, appearanceId: a.id, itemTitle: a.title, sourceId, date: a.date, colour, quote, note: null });
	}
	if (journal) {
		highlights.push({
			id: 'h-journal', appearanceId: journal.id, itemTitle: journal.title, sourceId: journal.sourceId, date: '2026-10-19', colour: 'sky',
			quote: 'Ando built the quiet first and let the house arrive inside it.', note: 'Same blue as the house in Ozu?'
		});
	}
	const notes: NoteRecord[] = [
		{
			id: 'n-blue-house', title: 'The blue house', date: '2026-10-21',
			highlightIds: ['h-blue-house', 'h-journal'], itemIds: [house?.itemId, journal?.itemId].filter((x): x is string => !!x)
		}
	];

	const sources: SourceRecord[] = SOURCES.map((s) => ({
		id: s.id, name: s.name, shelfId: s.shelf, kind: s.kind, followed: true,
		linkCreatedAt: s.linked ?? s.join, health: s.health ?? 'ok', priority: s.priority ?? 3, topics: []
	}));

	const suggestions: Suggestion[] = [
		{ id: 'sg-1', name: 'Architectural Review Japan', kind: 'feed', nearTerm: 'tadao-ando', simulated: true, reason: { kind: 'shared-term', code: 'term_frequent_neighbor', params: { term: 'Tadao Ando', count: 11 } } },
		{ id: 'sg-2', name: 'The Slow Kitchen', kind: 'podcast', nearTerm: 'tea-ceremony', simulated: true, reason: { kind: 'shared-term', code: 'term_frequent_neighbor', params: { term: 'the tea ceremony', count: 8 } } },
		{ id: 'sg-3', name: 'Chip Notes', kind: 'newsletter', nearTerm: 'nvidia', simulated: true, reason: { kind: 'shared-term', code: 'term_frequent_neighbor', params: { term: 'Nvidia', count: 9 } } }
	];

	return {
		paper: { slug: 'field-notes', name: 'Field Notes' }, now, shelves: SHELVES, sources, editions, appearances, highlights, notes, suggestions,
		limits: ['Follow dates are not kept, so the chart draws each source from the day it first printed.', 'Suggestions are simulated.']
	};
}

// ───────────────────────────── stress sets ─────────────────────────────

const SYLL = ['ar', 'be', 'cal', 'dor', 'el', 'fen', 'gar', 'hol', 'is', 'jun', 'kor', 'lun', 'mar', 'nov', 'ost', 'per', 'quin', 'rav', 'sol', 'tur', 'ul', 'vel', 'wyn', 'yar', 'zen'];
const NOUNS = ['Review', 'Daily', 'Letters', 'Notes', 'Courier', 'Hours', 'Wire', 'Journal', 'Almanac', 'Dispatch'];

/** A procedurally named paper of any size, for empty, tiny, and enormous cases. */
export function generated(options: { seed: number; sources: number; shelves: number; days: number; name: string; slug: string; unfiled?: number; cap?: number }): Evidence {
	const r = rng(options.seed);
	const hues = ['indigo', 'gold', 'plum', 'sencha', 'persimmon', 'hojicha', 'aubergine', 'matcha', 'sky', 'slate'];
	const shelves: Shelf[] = Array.from({ length: options.shelves }, (_, i) => ({ id: `sh-${i}`, name: `${pick(r, SYLL)}${pick(r, SYLL)}`.replace(/^./, (c) => c.toUpperCase()) + (i % 3 === 0 ? ' & things' : ''), hue: hues[i % hues.length] }));
	const sources: SourceRecord[] = [];
	const specs: { id: string; join: number; cadence: number; shelf: string | null }[] = [];
	for (let i = 0; i < options.sources; i++) {
		const nm = `${pick(r, SYLL)}${pick(r, SYLL)}${pick(r, SYLL)}`.replace(/^./, (c) => c.toUpperCase()) + ' ' + pick(r, NOUNS) + (r() < 0.1 ? ' of the Northern Interior Provinces' : '');
		const shelf = i < (options.unfiled ?? 0) ? null : pick(r, shelves).id;
		const join = Math.floor(r() * options.days * 0.8);
		sources.push({ id: `g-${i}`, name: nm, shelfId: shelf, kind: pick(r, ['feed', 'video', 'podcast', 'newsletter', 'news'] as const), followed: r() > 0.04, linkCreatedAt: iso(at('2026-01-05') + join * DAY), health: r() < 0.05 ? 'quiet' : 'ok', priority: 3, topics: [] });
		specs.push({ id: `g-${i}`, join, cadence: 0.05 + r() * 0.4, shelf });
	}
	const editions: EditionRecord[] = [];
	const appearances: Appearance[] = [];
	const vocab = Array.from({ length: 24 }, () => `${pick(r, SYLL)}${pick(r, SYLL)}`.replace(/^./, (c) => c.toUpperCase()));
	for (let d = 0; d < options.days; d++) {
		const date = iso(at('2026-01-05') + d * DAY);
		const number = d + 1;
		let n = 0;
		const order = specs.map((x) => [r(), x] as const).sort((x, y) => x[0] - y[0]);
		for (const [, s] of order) {
			if (s.join > d) continue;
			if (s.join !== d && r() > s.cadence) continue;
			if (n >= (options.cap ?? 16)) break;
			const A = pick(r, vocab); const B = pick(r, vocab);
			appearances.push({
				id: `a-${number}-${n}`, itemId: `i-${s.id}-${number}`, editionNumber: number, date, sourceId: s.id, sectionKey: 'more',
				title: `${A} and ${B}: a report`, author: r() < 0.5 ? `${pick(r, vocab)} ${pick(r, vocab)}` : null, place: null, picture: r() < 0.3 ? { subject: 'frame', tone: pick(r, TONES) } : null, topics: [], reasons: [{ kind: 'qualified', code: 'in_scope_new_piece', params: {} }]
			});
			n++;
		}
		editions.push({ number, date, itemCount: n });
	}
	return { paper: { slug: options.slug, name: options.name }, now: iso(at('2026-01-05') + options.days * DAY), shelves, sources, editions, appearances, highlights: [], notes: [], suggestions: [], limits: [] };
}

export function fixture(name: FixtureName): Evidence {
	switch (name) {
		case 'day-one': return { ...generated({ seed: 1, sources: 0, shelves: 0, days: 0, name: 'Your first paper', slug: 'day-one' }), now: '2026-12-12' };
		case 'first': {
			const e = generated({ seed: 2, sources: 1, shelves: 1, days: 1, name: 'Your first paper', slug: 'first' });
			e.sources[0].name = 'Harbor Post';
			e.sources[0].shelfId = e.shelves[0].id;
			e.shelves[0].name = 'News';
			return e;
		}
		case 'twelve': return generated({ seed: 12, sources: 12, shelves: 4, days: 90, name: 'The Specialist', slug: 'twelve' });
		case 'messy': return generated({ seed: 600, sources: 600, shelves: 11, days: 200, name: 'Everything, Always', slug: 'messy', unfiled: 140, cap: 90 });
		default: return richEvidence();
	}
}
