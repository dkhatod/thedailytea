import { describe, expect, it } from 'vitest';
import {
	DERIVED,
	HEIGHT_CHOICES,
	LOOK_CHOICES,
	SIZED_LOOKS,
	WIDTH_CHOICES,
	appearancesOf,
	applyLayoutForm,
	ITEM_KINDS,
	KINDS,
	composable,
	describeLayoutFault,
	pageOf,
	setBlockLook,
	splitTags,
	type Layout,
	type ResolvedBlock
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
		// The paper's frozen type: the page fields sit inside it, so a save that
		// touches the page must carry the face through.
		type: { family: 'source-serif-4', weight: 400 },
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
		// The submitted kinds are ignored, and the stored key is dropped.
		expect(front.feed).toEqual({ tags: ['news'] });
		expect(front.blocks?.map((block) => block.style)).toEqual(['lead', 'brief']);
		expect(latest.feed).toEqual({});
		expect(latest.pages).toBe('dynamic');
	});

	it('writes the page the reader chose, and keeps the rest of the type', () => {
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
				'type.page': 'letter',
				'type.margin_mm.top': '22',
				'type.margin_mm.right': '12',
				'type.margin_mm.bottom': '10',
				'type.margin_mm.left': '12'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.type).toEqual({
			family: 'source-serif-4',
			weight: 400,
			page: 'letter',
			margin_mm: { top: 22, right: 12, bottom: 10, left: 12 }
		});
	});

	it('keeps the stored page when the form does not carry one', () => {
		// The dialog and any older form post sections only; a surface that does
		// not offer the page must not reset it.
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({ 'sections.0.key': 'front', 'sections.0.title': 'Front', 'sections.0.pages': '1' })
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.type).toEqual(stored().type);
	});

	it('refuses a page the paper cannot print, naming the field', () => {
		const size = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'type.page': 'tabloid'
			})
		);
		expect(size).toEqual({ ok: false, message: 'Page: choose A4 or US Letter.' });

		for (const [edge, value] of [
			['top', '9'],
			['right', '41'],
			['bottom', ''],
			['left', '1.5']
		]) {
			const margin = applyLayoutForm(
				stored(),
				presets,
				form({
					'sections.0.key': 'front',
					'sections.0.title': 'Front',
					'sections.0.pages': '1',
					[`type.margin_mm.${edge}`]: value
				})
			);
			expect(margin).toEqual({
				ok: false,
				message: `Page: the ${edge} margin must be 10 to 40 mm.`
			});
		}
	});

	it('offers the item kinds the composer knows, as tag words', () => {
		// ADR-0046: a kind is a tag on a source, not a filter on a section. The
		// field suggests exactly the kinds an item can be.
		expect(ITEM_KINDS).toEqual(['article', 'video', 'audio', 'event']);
		expect(ITEM_KINDS).toEqual(KINDS.map((kind) => kind.value));
	});

	it('reads the overflow choice, and leaves a stored one alone when the form omits it', () => {
		// ADR-0047: a page saved before the control existed does not show it, so its
		// save must not reset the reader's choice to the default.
		const entries = {
			'sections.0.key': 'front',
			'sections.0.title': 'Front',
			'sections.0.pages': '1',
			'type.page': 'a4',
			'type.margin_mm.top': '18',
			'type.margin_mm.right': '16',
			'type.margin_mm.bottom': '10',
			'type.margin_mm.left': '16'
		};
		const storedLayout = { ...stored(), overflow: 'continue' as const };

		const stricter = applyLayoutForm(storedLayout, presets, form({ ...entries, overflow: 'strict' }));
		expect(stricter.ok && stricter.layout.overflow).toBe('strict');

		const silent = applyLayoutForm(storedLayout, presets, form(entries));
		expect(silent.ok && silent.layout.overflow).toBe('continue');
	});

	it('drops the keys schema 3 no longer reads, at every level', () => {
		// The shape a paper saved before ADR-0046 still has, and the reason the
		// preview answered 422 with `unknown_key` for `sections[0].feed.types`.
		const legacy: Layout = {
			schema: 3,
			name: 'Legacy',
			types: ['article'],
			sections: [
				{
					key: 'front',
					title: 'Front',
					pages: 1,
					types: ['article'],
					feed: { aliases: ['wire'], types: ['article', 'video'], tags: ['tech'] },
					blocks: [
						{ key: 'lead', style: 'lead', selection: { aliases: ['wire'], types: ['article'] } }
					]
				}
			]
		};

		const clean = composable(legacy);
		const [section] = clean.sections;
		expect(section).not.toHaveProperty('types');
		expect(section.feed).toEqual({ aliases: ['wire'], tags: ['tech'] });
		expect(section.blocks?.[0]?.selection).toEqual({ aliases: ['wire'] });
		// Nothing else moved, and the caller's layout is untouched.
		expect(section.title).toBe('Front');
		expect(section.blocks?.[0]?.style).toBe('lead');
		expect(legacy.sections[0]?.feed?.types).toEqual(['article', 'video']);
	});

	it('reads the stored page with its defaults', () => {
		expect(pageOf(stored())).toEqual({
			page: 'a4',
			margin_mm: { top: 18, right: 16, bottom: 10, left: 16 }
		});
		expect(pageOf({ schema: 3, name: 'x', sections: [], type: { page: 'letter' } })).toEqual({
			page: 'letter',
			margin_mm: { top: 18, right: 16, bottom: 10, left: 16 }
		});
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
		expect(parsed.layout.sections[0].feed).toEqual({ tags: ['Tech', 'Local'] });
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
		expect(parsed.layout.sections[0].feed).toEqual({});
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
		expect(parsed.layout.sections[0].feed).toEqual({});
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

	it('reads the section order and the quiet line, and keeps a field the form omits', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.rank': 'soonest_first',
				'sections.0.empty': 'Nothing announced today.'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const section = parsed.layout.sections[0];
		expect(section.rank).toBe('soonest_first');
		expect(section.empty).toBe('Nothing announced today.');
	});

	it('keeps the stored order when the form does not send one', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		// `stored()` ranks by source priority; an older form keeps that.
		expect(parsed.layout.sections[0].rank).toBe('source_priority');
	});

	it('refuses an order the backend does not know instead of storing it', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.rank': 'most_clicked'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		// The stored value stood: the save path is where an unknown name is refused.
		expect(parsed.layout.sections[0].rank).toBe('source_priority');
	});

	it('clears the quiet line when the reader empties it', () => {
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.empty': ''
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].empty).toBeUndefined();
	});

	it('drops the archive flag when a block becomes a contents block', () => {
		// The save path refuses the flag on a pointer block (ADR-0059), so the form
		// must not carry a stored `true` across a look change.
		const parsed = applyLayoutForm(
			stored(),
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.blocks.0.key': 'lead',
				'sections.0.blocks.0.look': 'contents',
				'sections.0.blocks.0.from': 'latest',
				'sections.0.blocks.0.allow_archive': 'on'
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		const block = (parsed.layout.sections[0].blocks ?? [])[0];
		expect(block.look).toBe('contents');
		expect(block.allow_archive).toBeUndefined();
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

describe('the geometry a block leaves to the composer (ADR-0076)', () => {
	/** The one block of the front section, after a save that posted these fields. */
	function savedBlock(
		block: Record<string, unknown>,
		fields: Record<string, string> = {}
	): Record<string, unknown> {
		const layout = stored();
		layout.sections[0].blocks = [block as never];
		const parsed = applyLayoutForm(
			layout,
			presets,
			form({
				'sections.0.key': 'front',
				'sections.0.title': 'Front',
				'sections.0.pages': '1',
				'sections.0.blocks.0.key': 'lead',
				'sections.0.blocks.0.max': '2',
				...fields
			})
		);
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) throw new Error(parsed.message);
		return (parsed.layout.sections[0].blocks ?? [])[0] as Record<string, unknown>;
	}

	it('saves a block that chose nothing without the three keys', () => {
		// The surface posts `derived` for each field it left to the composer. None
		// of it becomes a key: a stored default would freeze today's answer into
		// every saved paper, which is the way ADR-0076 says this change is wrong.
		const block = savedBlock(
			{ key: 'lead', style: 'lead', max: 1, allow_archive: false },
			{
				'sections.0.blocks.0.look': DERIVED,
				'sections.0.blocks.0.width': DERIVED,
				'sections.0.blocks.0.height': DERIVED
			}
		);
		expect(block).toEqual({ key: 'lead', style: 'lead', max: 2, allow_archive: false });
		expect(Object.keys(block).sort()).toEqual(['allow_archive', 'key', 'max', 'style']);
	});

	it('deletes a key the reader returned to the composer', () => {
		const block = savedBlock(
			{ key: 'lead', style: 'lead', max: 1, look: 'tile', width: 'full', height: 'quarter' },
			{
				'sections.0.blocks.0.look': DERIVED,
				'sections.0.blocks.0.width': DERIVED,
				'sections.0.blocks.0.height': DERIVED
			}
		);
		expect(block).toEqual({ key: 'lead', style: 'lead', max: 2, allow_archive: false });
	});

	it('stores the one field the reader chose, and leaves the others silent', () => {
		const block = savedBlock(
			{ key: 'lead', style: 'lead', max: 1 },
			{
				'sections.0.blocks.0.look': 'tile',
				'sections.0.blocks.0.width': DERIVED,
				'sections.0.blocks.0.height': DERIVED
			}
		);
		expect(block.look).toBe('tile');
		expect('width' in block).toBe(false);
		expect('height' in block).toBe(false);
	});

	it('keeps a stored key when the form does not show the field', () => {
		// An older page, or a surface without these controls, must save the paper
		// whole: silence in the form is not a request to clear anything.
		const block = savedBlock({ key: 'lead', style: 'lead', max: 1, look: 'tile' });
		expect(block.look).toBe('tile');
	});

	it('never sends the default the server resolved back to the paper', () => {
		const resolved: ResolvedBlock = {
			look: 'story',
			width: 'auto',
			height: 'auto',
			decided_by: { kind: 'block', code: 'style', params: { style: 'lead' } },
			because: null,
			adjusted_from: null
		};
		const chosen = { look: null, width: null, height: null };
		const block = savedBlock({ key: 'lead', style: 'lead', max: 1, resolved, chosen });
		expect('resolved' in block).toBe(false);
		// The choice is its own stored key (`look`, `width`, `height`), never this
		// answer beside it, so a save cannot freeze one (Q70).
		expect('chosen' in block).toBe(false);
		// The draft a preview sends carries the same answer; `composable` strips it
		// even when a form submitted no block at all.
		const draft = stored();
		draft.sections[0].blocks = [{ key: 'lead', style: 'lead', max: 1, resolved, chosen }];
		expect(composable(draft).sections[0].blocks?.[0]).not.toHaveProperty('resolved');
		expect(composable(draft).sections[0].blocks?.[0]).not.toHaveProperty('chosen');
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

	it('names the look the composer resolved for a block that chose none', () => {
		const withDefault = layout();
		withDefault.sections[0].blocks![0] = {
			key: 'podcasts',
			selection: { aliases: ['spotify'] },
			resolved: {
				look: 'row',
				width: 'auto',
				height: 'auto',
				decided_by: { kind: 'block', code: 'selection-pins', params: { kind: 'podcast' } },
				because: null,
				adjusted_from: null
			}
		};
		expect(appearancesOf(withDefault, { alias: 'spotify' })[0]?.look).toBe('row');
		// Without the server's answer nothing is invented: `auto` is what the page
		// will decide, and the source card says so.
		expect(appearancesOf(layout(), { alias: 'spotify' })[0]?.look).toBe('auto');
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

	it('posts back no resolved default, because its answer is posted whole', () => {
		const withDefault: Layout = {
			...layout,
			sections: [
				{
					...layout.sections[0],
					blocks: [
						{
							key: 'podcasts',
							max: 4,
							resolved: {
								look: 'row',
								width: 'auto',
								height: 'auto',
								decided_by: { kind: 'block', code: 'look', params: {} },
								because: null,
								adjusted_from: null
							}
						}
					]
				}
			]
		};
		const parsed = setBlockLook(withDefault, 0, 'podcasts', 'line');
		expect(parsed.ok).toBe(true);
		if (!parsed.ok) return;
		expect(parsed.layout.sections[0].blocks?.[0]).toEqual({
			key: 'podcasts',
			max: 4,
			look: 'line'
		});
	});

	it('refuses a block that is gone', () => {
		expect(setBlockLook(layout, 0, 'missing', 'line').ok).toBe(false);
		expect(setBlockLook(layout, 9, 'podcasts', 'line').ok).toBe(false);
	});
});
