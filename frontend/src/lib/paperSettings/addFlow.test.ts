import { describe, expect, it } from 'vitest';

import {
	EXT_SHORTHANDS,
	destinationModel,
	extListForPrefix,
	extWaitFor,
	initialOf,
	kindLabel,
	looksLikeUrl,
	parseShorthand,
	searchLibrary,
	sectionPath
} from './addFlow';
import type { ShelfRule } from './rules';
import type { SectionRow, SourceRow } from './types';

                                    

const sec = (over: Partial<SectionRow> & Pick<SectionRow, 'id' | 'name'>): SectionRow => ({
	parent: null,
	room: 'usual',
	hidden: false,
	position: null,
	...over
});

const SECTIONS: SectionRow[] = [
	sec({ id: 'watching', name: 'Watching', position: 0 }),
	sec({ id: 'anime', name: 'Anime', parent: 'watching', position: 0 }),
	sec({ id: 'reading', name: 'Reading', position: 1 }),
	sec({ id: 'fieldnotes', name: 'Fieldnotes', parent: 'reading', position: 0 }),
	sec({ id: 'orphan', name: 'Orphan', parent: 'ghost', position: 2 })
];

const src = (over: Partial<SourceRow> & Pick<SourceRow, 'id' | 'name'>): SourceRow => ({
	alias: null,
	inPaper: false,
	desk: null,
	treatment: null,
	muted: false,
	kinds: [],
	tags: [],
	health: 'ok',
	failing: false,
	quiet: false,
	changed: false,
	recentTitles: [],
	url: null,
	...over
});

const VELVET = src({
	id: 'velvet',
	name: 'Velvet Noise',
	alias: 'vn',
	kinds: ['newsletter'],
	tags: ['music', 'fieldnotes'],
	url: 'https://velvetnoise.substack.com'
});
const MARA = src({
	id: 'mara',
	name: 'Mara Ellis',
	inPaper: true,
	desk: 'watching',
	kinds: ['video'],
	tags: ['cinema'],
	url: 'https://youtube.com/@maraellis'
});
const HALFTONE = src({
	id: 'halftone',
	name: 'Halftone Review',
	inPaper: true,
	desk: null,
	kinds: ['article'],
	tags: ['fieldnotes', 'print'],
	url: 'https://medium.com/@halftone'
});
const SOURCES: SourceRow[] = [VELVET, MARA, HALFTONE];

const rule = (over: Partial<ShelfRule> & Pick<ShelfRule, 'id' | 'sectionId'>): ShelfRule => ({
	mode: 'suggest',
	conditions: [{ field: 'kind', op: 'is', value: 'video' }],
	enabled: true,
	...over
});

                                          

describe('EXT_SHORTHANDS (ported from the mock)', () => {
	it('keeps the mock order, labels, hints and examples', () => {
		expect(EXT_SHORTHANDS.map((e) => e.key)).toEqual([
			'substack',
			'youtube',
			'medium',
			'reddit',
			'bluesky'
		]);
		const byKey = new Map(EXT_SHORTHANDS.map((e) => [e.key, e]));
		expect(byKey.get('substack')?.label).toBe('Substack');
		expect(byKey.get('substack')?.hint).toBe('a newsletter');
		expect(byKey.get('substack')?.url('velvetnoise')).toBe('velvetnoise.substack.com');
		expect(byKey.get('youtube')?.url('cornercinema')).toBe('youtube.com/@cornercinema');
		expect(byKey.get('medium')?.url('halftone')).toBe('medium.com/@halftone');
		expect(byKey.get('reddit')?.url('typography')).toBe('reddit.com/r/typography');
		expect(byKey.get('bluesky')?.url('halftone.bsky.social')).toBe(
			'bsky.app/profile/halftone.bsky.social'
		);
	});

	it('carries the yt and bsky aliases', () => {
		const aliases = new Map(EXT_SHORTHANDS.map((e) => [e.key, e.aliases]));
		expect(aliases.get('youtube')).toContain('yt');
		expect(aliases.get('bluesky')).toContain('bsky');
	});
});

describe('parseShorthand', () => {
	it('resolves @substack handle with a structured via line source', () => {
		const p = parseShorthand('@substack velvetnoise');
		expect(p?.url).toBe('velvetnoise.substack.com');
		expect(p?.via).toBe('Substack · velvetnoise → velvetnoise.substack.com');
		expect(p?.handle).toBe('velvetnoise');
		expect(p?.ext.key).toBe('substack');
	});

	it('resolves aliases and strips a leading @ from the handle', () => {
		expect(parseShorthand('@yt cornercinema')?.url).toBe('youtube.com/@cornercinema');
		expect(parseShorthand('@bsky halftone.bsky.social')?.url).toBe(
			'bsky.app/profile/halftone.bsky.social'
		);
		expect(parseShorthand('@youtube @cornercinema')?.handle).toBe('cornercinema');
	});

	it('is case-insensitive on the key and accepts / and : separators like the mock', () => {
		expect(parseShorthand('@SUBSTACK velvetnoise')?.url).toBe('velvetnoise.substack.com');
		expect(parseShorthand('@medium/halftone')?.url).toBe('medium.com/@halftone');
		expect(parseShorthand('@reddit: typography')?.url).toBe('reddit.com/r/typography');
	});

	it('returns null for anything that is not a completed shorthand', () => {
		expect(parseShorthand('@substack')).toBeNull();
		expect(parseShorthand('@substack ')).toBeNull();
		expect(parseShorthand('@unknownthing velvetnoise')).toBeNull();
		expect(parseShorthand('substack velvetnoise')).toBeNull();
		expect(parseShorthand('velvetnoise.substack.com')).toBeNull();
		expect(parseShorthand('')).toBeNull();
	});
});

describe('extListForPrefix / extWaitFor', () => {
	it('filters by key or alias prefix, case-insensitively', () => {
		expect(extListForPrefix('').map((e) => e.key)).toHaveLength(5);
		expect(extListForPrefix('s').map((e) => e.key)).toEqual(['substack']);
		expect(extListForPrefix('Y').map((e) => e.key)).toEqual(['youtube']);
		expect(extListForPrefix('yt').map((e) => e.key)).toEqual(['youtube']);
		expect(extListForPrefix('bs').map((e) => e.key)).toEqual(['bluesky']);
		expect(extListForPrefix('zzz')).toEqual([]);
	});

	it('waits after a known key (or alias) plus trailing space, before a handle exists', () => {
		expect(extWaitFor('@substack ')?.key).toBe('substack');
		expect(extWaitFor('@yt ')?.key).toBe('youtube');
		expect(extWaitFor('@substack')).toBeNull();
		expect(extWaitFor('@substack velvetnoise')).toBeNull();
		expect(extWaitFor('@nope ')).toBeNull();
	});
});

describe('looksLikeUrl (mock semantics)', () => {
	it('accepts bare domains, URLs with paths, and @handles', () => {
		expect(looksLikeUrl('velvetnoise.substack.com')).toBe(true);
		expect(looksLikeUrl('https://example.com/some/path?x=1')).toBe(true);
		expect(looksLikeUrl('@velvetnoise')).toBe(true);
	});

	it('rejects plain names and fragments', () => {
		expect(looksLikeUrl('velvet noise')).toBe(false);
		expect(looksLikeUrl('mara')).toBe(false);
		expect(looksLikeUrl('')).toBe(false);
	});
});

                                          

describe('searchLibrary', () => {
	it('matches name, alias, kind and tag fragments case-insensitively', () => {
		expect(searchLibrary('VELVET', SOURCES).map((s) => s.id)).toEqual(['velvet']);
		expect(searchLibrary('vn', SOURCES).map((s) => s.id)).toEqual(['velvet']);
		expect(searchLibrary('newsletter', SOURCES).map((s) => s.id)).toEqual(['velvet']);
		expect(searchLibrary('cinema', SOURCES).map((s) => s.id)).toEqual(['mara']);
	});

	it('requires every token (AND), across fields', () => {
		expect(searchLibrary('velvet fieldnotes', SOURCES).map((s) => s.id)).toEqual(['velvet']);
		expect(searchLibrary('velvet video', SOURCES)).toEqual([]);
		expect(searchLibrary('halftone print', SOURCES).map((s) => s.id)).toEqual(['halftone']);
	});

	it('excludes nothing: in-paper and not-in-paper sources both come back, in order', () => {
		const hits = searchLibrary('fieldnotes', SOURCES);
		expect(hits.map((s) => s.id)).toEqual(['velvet', 'halftone']);
		expect(hits.map((s) => s.inPaper)).toEqual([false, true]);
	});

	it('returns nothing for an empty or unmatched query', () => {
		expect(searchLibrary('', SOURCES)).toEqual([]);
		expect(searchLibrary('   ', SOURCES)).toEqual([]);
		expect(searchLibrary('zzzqqq', SOURCES)).toEqual([]);
	});
});

                                            

describe('kindLabel', () => {
	it('maps the known kinds to reader words and capitalises the rest', () => {
		expect(kindLabel('video')).toBe('Video');
		expect(kindLabel('newsletter')).toBe('Newsletter');
		expect(kindLabel('article')).toBe('Writing');
		expect(kindLabel('podcast')).toBe('Podcast');
		expect(kindLabel('blog')).toBe('Blog');
		expect(kindLabel('')).toBe('');
	});
});

describe('initialOf', () => {
	it('takes the first letter, upper-cased, with a safe fallback', () => {
		expect(initialOf('Velvet Noise')).toBe('V');
		expect(initialOf('  mara')).toBe('M');
		expect(initialOf('')).toBe('?');
	});
});

describe('sectionPath', () => {
	it('joins a sub-section to its parent with ›', () => {
		expect(sectionPath('watching', SECTIONS)).toBe('Watching');
		expect(sectionPath('anime', SECTIONS)).toBe('Watching › Anime');
		expect(sectionPath('fieldnotes', SECTIONS)).toBe('Reading › Fieldnotes');
	});

	it('reads null and unknown ids as Unsorted, and a missing parent as the section itself', () => {
		expect(sectionPath(null, SECTIONS)).toBe('Unsorted');
		expect(sectionPath('nowhere', SECTIONS)).toBe('Unsorted');
		expect(sectionPath('orphan', SECTIONS)).toBe('Orphan');
	});
});

                                             

describe('destinationModel', () => {
	const videoToWatching = rule({ id: 'r1', sectionId: 'watching' });
	const videoToAnime = rule({ id: 'r2', sectionId: 'anime' });
	const labelFieldnotesAuto = rule({
		id: 'r3',
		sectionId: 'reading',
		mode: 'auto',
		conditions: [{ field: 'label', op: 'contains', value: 'fieldnotes' }]
	});

	it('auto wins: an auto match is reported beside (not instead of) suggestions', () => {
		const m = destinationModel({
			candidate: VELVET,
			sections: SECTIONS,
			rules: [labelFieldnotesAuto],
			currentSectionId: 'watching'
		});
		expect(m.auto?.params.sectionId).toBe('reading');
		expect(m.auto?.params.ruleId).toBe('r3');
		expect(m.suggestions).toEqual([]);
	});

	it('keeps suggest mode out of auto, and disabled rules match nothing', () => {
		const m = destinationModel({
			candidate: MARA,
			sections: SECTIONS,
			rules: [videoToWatching, rule({ id: 'off', sectionId: 'reading', mode: 'auto', enabled: false })],
			currentSectionId: null
		});
		expect(m.auto).toBeNull();
		expect(m.suggestions.map((s) => s.section.id)).toEqual(['watching']);
	});

	it('dedupes suggestions to one per section (first matching rule wins)', () => {
		const dup = rule({ id: 'r1b', sectionId: 'watching' });
		const m = destinationModel({
			candidate: MARA,
			sections: SECTIONS,
			rules: [videoToWatching, dup, videoToAnime],
			currentSectionId: null
		});
		expect(m.suggestions.map((s) => s.section.id)).toEqual(['watching', 'anime']);
		expect(m.suggestions[0]?.match.params.ruleId).toBe('r1');
		expect(m.suggestions[0]?.match.params.conditions).toEqual(
			videoToWatching.conditions
		);
	});

	it('skips suggestions whose section no longer exists', () => {
		const ghost = rule({ id: 'rg', sectionId: 'ghost-section' });
		const m = destinationModel({
			candidate: MARA,
			sections: SECTIONS,
			rules: [ghost, videoToWatching],
			currentSectionId: 'reading'
		});
		expect(m.suggestions.map((s) => s.section.id)).toEqual(['watching']);
	});

	it('preselects: first suggestion, then the current section, then Unsorted (null)', () => {
		const withSuggestion = destinationModel({
			candidate: MARA,
			sections: SECTIONS,
			rules: [videoToWatching],
			currentSectionId: 'reading'
		});
		expect(withSuggestion.preselectSectionId).toBe('watching');

		const withCurrent = destinationModel({
			candidate: VELVET,
			sections: SECTIONS,
			rules: [],
			currentSectionId: 'reading'
		});
		expect(withCurrent.preselectSectionId).toBe('reading');

		const neither = destinationModel({
			candidate: VELVET,
			sections: SECTIONS,
			rules: [],
			currentSectionId: null
		});
		expect(neither.preselectSectionId).toBeNull();

		const staleCurrent = destinationModel({
			candidate: VELVET,
			sections: SECTIONS,
			rules: [],
			currentSectionId: 'deleted-section'
		});
		expect(staleCurrent.preselectSectionId).toBeNull();
	});

	it('lists every section tree-ordered (tops by position, kids under their top) with paths', () => {
		const m = destinationModel({
			candidate: null,
			sections: SECTIONS,
			rules: [],
			currentSectionId: null
		});
		expect(m.allSections.map((s) => s.section.id)).toEqual([
			'watching',
			'anime',
			'reading',
			'fieldnotes',
			'orphan'
		]);
		expect(m.allSections.map((s) => s.path)).toEqual([
			'Watching',
			'Watching › Anime',
			'Reading',
			'Reading › Fieldnotes',
			'Orphan'
		]);
		expect(m.allSections.map((s) => s.depth)).toEqual([0, 1, 0, 1, 0]);
		expect(m.auto).toBeNull();
		expect(m.suggestions).toEqual([]);
	});
});
