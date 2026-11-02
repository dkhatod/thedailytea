import { describe, expect, it } from 'vitest';
import {
	HEIGHT_CHOICES,
	LOOK_CHOICES,
	SIZED_LOOKS,
	WIDTH_CHOICES,
	appearancesOf,
	applyLayoutForm,
	describeLayoutFault,
	setBlockLook,
	splitTags,
	type Layout
} from './layout';

const preset = (): Layout => ({
	schema: 3,
	name: 'Front page',
	sections: [
		{ key: 'front', title: 'Front Page', pages: 1, feed: { types: ['article'] }, blocks: [] },
		{
			key: 'latest',
			title: 'Latest',
			feed: { types: ['article'] },
			window: '7d',
			rank: 'newest_first',
			cap: 20,
			empty: 'Nothing else.'
		}
	]
});

const presets = { front_page: preset() };

function form(entries: Record<string, string | string[]>): FormData {
	const data = new FormData();
	for (const [name, value] of Object.entries(entries)) {
		for (const one of Array.isArray(value) ? value : [value]) data.append(name, one);
	}
	return data;
}

function stored(): Layout {
	return {
		...preset(),
		sections: [
			{
				key: 'front',
				title: 'Front Page',
				pages: 1,
				feed: { types: ['article'], tags: ['news'] },
				window: '7d',
				rank: 'source_priority',
				cap: 20,
				empty: 'Nothing new.',
				blocks: [
					{ key: 'lead', style: 'lead', max: 1, allow_archive: false },
					{ key: 'rail', style: 'brief', max: 4, selection: { media: 'video' } }
				]
			},
			{ key: 'latest', title: 'Latest', feed: { types: ['article'] }, window: '7d' }
		]
	};
}

describe('applyLayoutForm', () => {
	it('merges the controls into the stored layout and keeps the rest', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'The Front',
				'sections.0.pages': '2',
				'sections.0.window': '24h',
				'sections.0.types': ['article'],
				'sections.1.key': 'latest',
				'sections.1.title': 'Latest',
				'sections.1.pages': 'dynamic',
				'sections.1.window': '3d',
				'sections.1.types': ['article', 'video']
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;

		const [front, latest] = parsed.layout.sections;
		expect(front.title).toBe('The Front');
		expect(front.pages).toBe(2);
		expect(front.window).toBe('24h');
		// Not offered by this slice, so carried through:
		expect(front.rank).toBe('source_priority');
		expect(front.cap).toBe(20);
		expect(front.empty).toBe('Nothing new.');
		expect(front.feed).toEqual({ types: ['article'], tags: ['news'] });
		expect(front.blocks?.map((block) => block.style)).toEqual(['lead', 'brief']);
		expect(latest.feed).toEqual({ types: ['article', 'video'] });
		expect(latest.pages).toBe('dynamic');
	});

	it('reads one tag field, splitting commas and dropping a case repeat', () => {
		expect(splitTags('  Tech , tech ,Local,, ')).toEqual(['Tech', 'Local']);
		expect(splitTags('  ')).toEqual([]);
		expect(splitTags(null)).toEqual([]);
	});

	it('writes chosen tags as the section feed tags', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.types': 'article',
				'sections.0.tags': 'Tech, Local'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		// A tag name is stored as-is; the composer matches it case-folded.
		expect(parsed.layout.sections[0].feed).toEqual({
			types: ['article'],
			tags: ['Tech', 'Local']
		});
	});

	it('drops the tags when the reader picks none, so every source prints', () => {
		const withChannels = stored();
		withChannels.sections[0].feed = { tags: ['Tech'], types: ['article'] };
		const parsed = applyLayoutForm(
			withChannels,
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.types': 'article',
				'sections.0.tags': ''
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].feed).toEqual({ types: ['article'] });
	});

	it('writes chosen sources as aliases by name', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.sources': ['alpha', 'beta'],
				'sections.0.types': 'article'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].feed).toEqual({
			aliases: ['alpha', 'beta'],
			types: ['article'],
			tags: ['news']
		});
	});

	it('drops the source list when the reader clears it', () => {
		const withAliases = stored();
		withAliases.sections[0].feed = { aliases: ['alpha'], types: ['article'] };
		const parsed = applyLayoutForm(
			withAliases,
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.types': 'article',
				'sections.0.tags': ''
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].feed).toEqual({ types: ['article'] });
	});

	it('takes a new section from the preset and gives the old last one a budget', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.1.key': 'latest',
				'sections.1.title': 'Latest',
				'sections.1.pages': 'dynamic',
				'sections.2.key': 'wire',
				'sections.2.title': 'The Wire',
				'sections.2.pages': 'dynamic'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections.map((section) => section.key)).toEqual(['front', 'latest', 'wire']);
		// `latest` stopped being last, so its growing budget became a fixed one.
		expect(parsed.layout.sections[1].pages).toBe(1);
		expect(parsed.layout.sections[2]).toMatchObject({
			key: 'wire',
			title: 'The Wire',
			pages: 'dynamic',
			window: '7d',
			rank: 'newest_first'
		});
	});

	it('reorders sections by their submitted order', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'latest',
				'sections.0.title': 'Latest',
				'sections.0.pages': '1',
				'sections.1.key': 'front',
				'sections.1.title': 'Front',
				'sections.1.pages': 'dynamic'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections.map((section) => section.key)).toEqual(['latest', 'front']);
	});

	it('reorders blocks and sets their maximum', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.blocks.0.key': 'rail',
				'sections.0.blocks.0.max': '6',
				'sections.0.blocks.1.key': 'lead',
				'sections.0.blocks.1.max': '2',
				'sections.0.blocks.1.allow_archive': 'on'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const blocks = parsed.layout.sections[0].blocks ?? [];
		expect(blocks.map((block) => block.key)).toEqual(['rail', 'lead']);
		expect(blocks[0].max).toBe(6);
		expect(blocks[0].allow_archive).toBe(false);
		expect(blocks[1].max).toBe(2);
		expect(blocks[1].allow_archive).toBe(true);
		// The block's role and media survive an edit that never mentions them.
		expect(blocks[0].style).toBe('brief');
		expect(blocks[0].selection).toEqual({ media: 'video' });
	});

	it('reads a block look and width, and keeps one it does not know', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.blocks.0.key': 'lead',
				'sections.0.blocks.0.look': 'row',
				'sections.0.blocks.0.width': 'half',
				'sections.0.blocks.1.key': 'rail',
				'sections.0.blocks.1.look': 'hologram'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const blocks = parsed.layout.sections[0].blocks ?? [];
		expect(blocks[0].look).toBe('row');
		expect(blocks[0].width).toBe('half');
		// A value outside the menu is refused by the server; the form drops it
		// rather than inventing a block the reader never chose.
		expect(blocks[1].look).toBeUndefined();
	});

	it('reads a block size, and drops one it does not know (ADR-0044)', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.blocks.0.key': 'lead',
				'sections.0.blocks.0.height': 'half',
				'sections.0.blocks.1.key': 'rail',
				'sections.0.blocks.1.height': 'tallish'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const blocks = parsed.layout.sections[0].blocks ?? [];
		expect(blocks[0].height).toBe('half');
		// A value outside the menu is the server's to refuse; the form drops it.
		expect(blocks[1].height).toBeUndefined();
	});

	it('reads a block’s contents targets, and clears them on another look', () => {
		const data = new FormData();
		data.set('sections.0.key', 'front');
		data.set('sections.0.title', 'Front');
		data.set('sections.0.pages', '1');
		data.set('sections.0.blocks.0.key', 'inside');
		data.set('sections.0.blocks.0.look', 'contents');
		data.append('sections.0.blocks.0.from', 'latest');
		data.append('sections.0.blocks.0.from', 'money');
		data.set('sections.0.blocks.0.tags', 'tech, Tech, local');
		const parsed = applyLayoutForm(stored(), presets, data);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const block = parsed.layout.sections[0].blocks?.[0];
		expect(block?.from).toEqual(['latest', 'money']);
		// Tags are trimmed and de-duplicated, the way a section's tags are.
		expect(block?.tags).toEqual(['tech', 'local']);

		// The same block changed to Headlines loses its targets: the save path
		// refuses them there, so the form must not carry them (ADR-0045 §2).
		data.set('sections.0.blocks.0.look', 'line');
		const changed = applyLayoutForm(parsed.layout, presets, data);
		expect(changed.ok).toBe(true);
		if (!changed.ok) return;
		const line = changed.layout.sections[0].blocks?.[0];
		expect(line?.from).toBeUndefined();
		expect(line?.tags).toBeUndefined();
	});

	it('refuses a page budget outside the range', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({ 'sections.0.key': 'front', 'sections.0.title': 'Front', 'sections.0.pages': '0' })
		);
		expect(parsed.ok).toBe(false);
		if (parsed.ok) return;
		expect(parsed.message).toMatch(/page budget/);
	});

	it('refuses a section with no title', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({ 'sections.0.key': 'front', 'sections.0.title': '  ', 'sections.0.pages': '1' })
		);
		expect(parsed.ok).toBe(false);
	});

	it('refuses a form with no sections', () => {
		const parsed = applyLayoutForm(stored(), presets, form({}));
		expect(parsed.ok).toBe(false);
	});
});

describe('describeLayoutFault', () => {
	it('names the section, the block and the field in one sentence', () => {
		expect(describeLayoutFault({ field: 'sections[1].blocks[2].max', code: 'out_of_range' })).toBe(
			'Section 2, block 3: Most items must be a whole number in range.'
		);
	});

	it('names the section for a section field', () => {
		expect(describeLayoutFault({ field: 'sections[0].pages', code: 'out_of_range' })).toBe(
			'Section 1: Pages must be a whole number in range.'
		);
	});

	it('falls back to the field path for an unexpected shape', () => {
		expect(describeLayoutFault({ field: 'schema', code: 'bad_value' })).toBe(
			'schema: is not one of the available choices.'
		);
	});
});


describe('the contents look', () => {
	it('is offered as Contents, after the other looks', () => {
		expect(LOOK_CHOICES.at(-1)?.value).toBe('contents');
		expect(LOOK_CHOICES.at(-1)?.label).toBe('Contents');
	});

	it('takes a size, because its entries are atomic', () => {
		expect(SIZED_LOOKS.has('contents')).toBe(true);
	});
});

describe('the size menu', () => {
	it('offers "as needed" first, then the page shares (ADR-0044)', () => {
		expect(HEIGHT_CHOICES.map((choice) => choice.value)).toEqual([
			'auto',
			'quarter',
			'half',
			'page'
		]);
	});

	it('names only the looks that spend a size', () => {
		expect([...SIZED_LOOKS].sort()).toEqual(['agenda', 'contents', 'line', 'row', 'tile']);
		expect(SIZED_LOOKS.has('story')).toBe(false);
	});
});

describe('the look and width menus', () => {
	it('offer Automatic first, then the closed set', () => {
		expect(LOOK_CHOICES[0].value).toBe('auto');
		expect(WIDTH_CHOICES[0].value).toBe('auto');
		expect(WIDTH_CHOICES.map((choice) => choice.value)).toEqual([
			'auto',
			'narrow',
			'half',
			'wide',
			'full'
		]);
	});

	it('explain every choice in one line', () => {
		for (const choice of [...LOOK_CHOICES, ...WIDTH_CHOICES]) {
			expect(choice.hint.length).toBeGreaterThan(10);
		}
	});
});

describe('appearancesOf', () => {
	const layout = (): Layout => ({
		...stored(),
		sections: [
			{
				key: 'listen',
				title: 'Listening',
				pages: 1,
				blocks: [
					{ key: 'podcasts', selection: { aliases: ['spotify'], types: ['podcast'] } },
					{ key: 'music', selection: { aliases: ['bandcamp'] } }
				]
			},
			{
				key: 'live',
				title: 'What is on',
				pages: 1,
				feed: { tags: ['gigs'] },
				blocks: [{ key: 'calendar', look: 'agenda' }]
			}
		]
	});

	it('finds the blocks that pin the source by name', () => {
		expect(appearancesOf(layout(), { alias: 'spotify' })).toEqual([
			{
				sectionIndex: 0,
				section: 'Listening',
				blockIndex: 0,
				blockKey: 'podcasts',
				blockLabel: 'Main',
				look: 'auto',
				because: 'alias'
			},
		]);
	});

	it('lists a tag-matched block as a note, not an edit', () => {
		const found = appearancesOf(layout(), { alias: 'dj', channels: ['Gigs'] });
		expect(found.map((one) => [one.section, one.because])).toEqual([['What is on', 'tag']]);
	});

	it('finds nothing for a source no block mentions', () => {
		expect(appearancesOf(layout(), { alias: 'nowhere' })).toEqual([]);
	});
});

describe('setBlockLook', () => {
	const layout: Layout = {
		...stored(),
		sections: [
			{ key: 'listen', title: 'Listening', pages: 1, blocks: [{ key: 'podcasts', max: 4 }] }
		]
	};

	it('sets the look on one block and leaves the rest alone', () => {
		const parsed = setBlockLook(layout, 0, 'podcasts', 'line');
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].blocks?.[0]).toEqual({ key: 'podcasts', max: 4, look: 'line' });
	});

	it('refuses a name the paper cannot print', () => {
		const parsed = setBlockLook(layout, 0, 'podcasts', 'hologram');
		expect(parsed.ok).toBe(false);
	});

	it('refuses a block that is gone', () => {
		expect(setBlockLook(layout, 0, 'missing', 'line').ok).toBe(false);
		expect(setBlockLook(layout, 9, 'podcasts', 'line').ok).toBe(false);
	});
});
