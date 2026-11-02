import { describe, expect, it } from 'vitest';
import type { Block, Section } from './layout';
import {
	blockTitle,
	describeArchive,
	describeKinds,
	describePages,
	describeSources,
	describeWindow,
	summarizeBlock,
	summarizeSection
} from './summary';

function section(patch: Partial<Section> = {}): Section {
	return {
		key: 'front',
		title: 'Front Page',
		pages: 1,
		window: '7d',
		feed: { tags: [], aliases: [], types: [] },
		blocks: [{ key: 'lead', style: 'lead', max: 1 }],
		...patch
	} as Section;
}

describe('a section, in one sentence', () => {
	it('says every source, the window, and that nothing is filtered', () => {
		expect(summarizeSection(section(), { sources: 2 })).toBe(
			'Prints all 2 sources from the last 7 days: every kind. Up to 1 page, in 1 block.'
		);
	});

	it('names the tags it takes and the kinds it keeps', () => {
		const one = section({
			window: '24h',
			feed: { tags: ['Tech', 'Local'], aliases: [], types: ['article'] }
		});
		expect(summarizeSection(one, { sources: 3 })).toBe(
			'Prints sources tagged “Tech” and “Local” from the last 24 hours: articles. Up to 1 page, in 1 block.'
		);
	});

	it('adds pinned sources to the tag rule', () => {
		const one = section({
			feed: { tags: ['Tech'], aliases: ['a.feed', 'b.feed'], types: [] }
		});
		expect(describeSources(one, { sources: 4 })).toBe('sources tagged “Tech”, plus 2 pinned');
	});

	it('says when a section may run long, and how many blocks it has', () => {
		const one = section({
			pages: 'dynamic',
			blocks: [
				{ key: 'a', style: 'lead' },
				{ key: 'b', style: 'brief' }
			]
		});
		expect(describePages(one)).toBe('as long as its items need');
		expect(summarizeSection(one, { sources: 1 })).toBe(
			'Prints 1 source from the last 7 days: every kind. As long as its items need, in 2 blocks.'
		);
	});

	it('reads a single source as one source, not "all 1 sources"', () => {
		expect(describeSources(section(), { sources: 1 })).toBe('1 source');
		expect(describeSources(section(), { sources: 0 })).toBe('no source yet');
	});

	it('reads the window in a reader’s words', () => {
		expect(describeWindow('24h')).toBe('the last 24 hours');
		expect(describeWindow('3d')).toBe('the last 3 days');
		expect(describeWindow(undefined)).toBe('the last 7 days');
	});

	it('says "every kind" when no kind is ticked', () => {
		expect(describeKinds(section())).toBe('every kind');
	});
});

describe('a block, in the reader’s words', () => {
	it('names the styles people recognise', () => {
		expect(blockTitle({ key: 'a', style: 'lead' } as Block)).toBe('Lead story');
		expect(blockTitle({ key: 'b', style: 'brief' } as Block)).toBe('Brief');
		expect(blockTitle({ key: 'c' } as Block)).toBe('Story');
	});

	it('reports look and width only when they are not automatic', () => {
		expect(summarizeBlock({ key: 'a', style: 'lead', max: 3 } as Block)).toBe('3 items');
		expect(
			summarizeBlock({ key: 'a', style: 'lead', max: 4, look: 'tile', width: 'full' } as Block)
		).toBe('4 items, as covers, full-page width');
	});

	it('names a size in the reader’s words, and only when it is set (ADR-0044)', () => {
		expect(
			summarizeBlock({ key: 'a', max: 6, look: 'line', height: 'half' } as Block)
		).toBe('6 items, as headlines, half the page');
		expect(summarizeBlock({ key: 'a', max: 6, look: 'line', height: 'auto' } as Block)).toBe(
			'6 items, as headlines'
		);
	});

	it('states the archive rule it switches, with the bound it can prove', () => {
		expect(describeArchive({ key: 'a', style: 'lead', max: 3 } as Block, '24h')).toBe(
			'Also fill from the archive: an item older than the last 24 hours that has never printed. Up to 3 more items can come from it.'
		);
		expect(describeArchive({ key: 'a', style: 'lead', max: 1 } as Block, undefined)).toBe(
			'Also fill from the archive: an item older than the last 7 days that has never printed. 1 more item can come from it.'
		);
	});
});
