import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import BlockGeometry from './BlockGeometry.svelte';
import { DERIVED, applyLayoutForm, type Block, type Layout } from '../paper/layout';

/** A block as the fixtures write it, with the server's answer beside it. */
const silent: Block = {
	key: 'lead',
	style: 'lead',
	max: 1,
	resolved: {
		look: 'story',
		width: 'auto',
		height: 'auto',
		decided_by: { kind: 'block', code: 'style', params: { style: 'lead' } },
		because: null,
		adjusted_from: null
	}
};

const page = (block: Block, open = false): string =>
	render(BlockGeometry, {
		props: { block, prefix: 'sections.0.blocks.0', label: 'Lead story', open, ontoggle: () => {} }
	}).body;

/** One line of the markup around a match, so an assertion says what it found. */
function around(html: string, needle: string): string {
	const at = html.indexOf(needle);
	expect(at, `expected the markup to contain ${needle}`).toBeGreaterThanOrEqual(0);
	return html.slice(at, html.indexOf('>', at) + 1);
}

/**
 * What a browser would post from this markup: every named field, and only the
 * radio that is checked. It is the link between the controls and the payload —
 * a control the component renders but never names saves nothing.
 */
function posted(html: string): FormData {
	const data = new FormData();
	for (const tag of html.match(/<input[^>]*>/g) ?? []) {
		const name = /name="([^"]+)"/.exec(tag)?.[1];
		if (!name) continue;
		const type = /type="([^"]+)"/.exec(tag)?.[1] ?? 'text';
		const checked = /\schecked(=|\s|\/|>)/.test(tag);
		if (type === 'radio' && !checked) continue;
		data.append(name, /value="([^"]*)"/.exec(tag)?.[1] ?? '');
	}
	return data;
}

/** A paper with one block, saved through the surface's own form. */
function saved(block: Block, fields: FormData): Block {
	const layout: Layout = {
		schema: 3,
		name: 'The daily tea',
		sections: [{ key: 'front', title: 'Front', pages: 1, blocks: [block] }]
	};
	fields.set('sections.0.key', 'front');
	fields.set('sections.0.title', 'Front');
	fields.set('sections.0.pages', '1');
	fields.set('sections.0.blocks.0.key', block.key);
	if (!fields.has('sections.0.blocks.0.max')) fields.set('sections.0.blocks.0.max', '1');
	const parsed = applyLayoutForm(layout, { front_page: layout }, fields);
	expect(parsed.ok).toBe(true);
	if (!parsed.ok) throw new Error(parsed.message);
	return (parsed.layout.sections[0].blocks ?? [])[0] as Block;
}

describe('the geometry disclosure, closed', () => {
	it('is a button that says whether it is open', () => {
		const html = page(silent);
		expect(html).toContain('data-testid="block-geometry"');
		expect(around(html, 'data-testid="block-geometry"')).toContain('aria-expanded="false"');
		expect(html).toContain('aria-controls="sections-0-blocks-0-geometry"');
	});

	it('hides the menus but keeps their fields in the form', () => {
		const html = page(silent);
		expect(html).toContain('data-testid="block-geometry-body"');
		expect(around(html, 'data-testid="block-geometry-body"')).toContain('hidden');
		// The form must carry the block's answer even while the disclosure is
		// shut: a reader who never opens it still saves a whole block.
		expect(html).toContain('name="sections.0.blocks.0.look"');
		expect(html).toContain('name="sections.0.blocks.0.width"');
	});

	it('says which the reader decided, in one word', () => {
		expect(page(silent)).toContain('data-testid="block-geometry-state">the paper decides');
		expect(page({ ...silent, look: 'tile' })).toContain(
			'data-testid="block-geometry-state">chosen'
		);
	});
});

describe('the geometry disclosure, opened', () => {
	it('shows the menus and stops hiding them', () => {
		const html = page(silent, true);
		expect(around(html, 'data-testid="block-geometry"')).toContain('aria-expanded="true"');
		expect(around(html, 'data-testid="block-geometry-body"')).not.toContain('hidden');
	});

	it('shows the derived value as the resting option, checked', () => {
		const html = page(silent, true);
		expect(html).toContain('No choice — the paper prints Story');
		expect(html).toContain('Prints as Story. The page may still narrow it.');
		// The resting radio is the one that is checked, and it posts `derived`.
		expect(around(html, 'value="derived"')).toContain('checked');
		expect(html).toContain(`value="${DERIVED}"`);
		// No tile is checked, so a reader who picks nothing saves nothing: a
		// checked tile would be a posted value and freeze the default.
		expect(around(html, 'value="story"')).not.toContain('checked');
	});

	it('shows a chosen value as the checked tile and leaves "no choice" unchecked', () => {
		const html = page({ ...silent, look: 'tile' }, true);
		expect(around(html, 'value="tile"')).toContain('checked');
		expect(around(html, 'value="derived"')).not.toContain('checked');
		expect(html).toContain('Look, width and size');
	});

	it('states a look the paper moved, beside the one the reader chose', () => {
		// A tile chosen for a lead prints as a story. The panel may not show the
		// choice alone, and may not hide it when it differs (Q70).
		const html = page(
			{
				key: 'lead',
				style: 'lead',
				max: 1,
				look: 'tile',
				chosen: { look: 'tile', width: null, height: null },
				resolved: {
					look: 'story',
					width: 'auto',
					height: 'auto',
					decided_by: { kind: 'block', code: 'look', params: {} },
					because: 'role',
					adjusted_from: 'tile'
				}
			},
			true
		);
		expect(html).toContain('data-testid="look-override"');
		expect(html).toContain('You chose Covers; a lead prints as Story.');
		// The tile is still the checked option: the choice is stored, and shown.
		expect(around(html, 'value="tile"')).toContain('checked');
	});

	it('says nothing about a move when the paper kept the choice', () => {
		const html = page(
			{
				key: 'brief',
				style: 'brief',
				max: 1,
				look: 'row',
				chosen: { look: 'row', width: null, height: null },
				resolved: {
					look: 'row',
					width: 'auto',
					height: 'auto',
					decided_by: { kind: 'block', code: 'look', params: {} },
					because: null,
					adjusted_from: null
				}
			},
			true
		);
		expect(html).not.toContain('data-testid="look-override"');
		expect(html).not.toContain('You chose');
	});

	it('offers a size only where a size can stop the block', () => {
		const story = page(silent, true);
		expect(story).not.toContain('name="sections.0.blocks.0.height"');
		const tile = page(
			{
				...silent,
				resolved: {
					look: 'tile',
					width: 'auto',
					height: 'auto',
					decided_by: { kind: 'block', code: 'look', params: {} },
					because: null,
					adjusted_from: null
				}
			},
			true
		);
		expect(tile).toContain('name="sections.0.blocks.0.height"');
		expect(tile).toContain('No choice — the entries decide the height');
	});

	it('says the composer decides when the server sent no answer', () => {
		const html = page({ key: 'lead', style: 'lead', max: 1 }, true);
		expect(html).toContain('No choice — the paper decides');
		expect(html).toContain('The composer picks the look the items suit.');
	});

	it('reads a conditional answer as a conditional', () => {
		// `selection-pins:video` means “prints as Covers if it prints”: the composer
		// reads the kinds of the items it placed, and a settings page has not seen
		// them. The rendered words must carry the condition (Q65).
		const html = page(
			{
				key: 'watch',
				max: 1,
				selection: { media: 'video' },
				resolved: {
					look: 'tile',
					width: 'auto',
					height: 'auto',
					decided_by: { kind: 'block', code: 'selection-pins', params: { kind: 'video' } },
					because: null,
					adjusted_from: null
				}
			},
			true
		);
		expect(html).toContain('No choice — prints as Covers if it prints');
		expect(html).toContain('Prints as Covers if it prints: the paper picks from the items it finds.');
		// The reason travels with the control, so the words can be traced to the
		// rule that decided them (Q75: the code, not a spelled-out string).
		expect(around(html, 'data-decided-by')).toContain('data-decided-by="selection-pins"');
		// And not the flat promise the surface used to make.
		expect(html).not.toContain('No choice — the paper prints Covers');
	});

	it('says a block that can print nothing prints nothing', () => {
		const html = page(
			{
				key: 'lead',
				style: 'lead',
				max: 0,
				resolved: {
					look: null,
					width: null,
					height: null,
					decided_by: { kind: 'paper', code: 'nothing-to-print', params: {} },
					because: null,
					adjusted_from: null
				}
			},
			true
		);
		expect(html).toContain('No choice — this block prints nothing');
		expect(html).toContain('Prints nothing: this block allows no items.');
		expect(html).not.toContain('No choice — the paper decides');
	});
});

describe('the payload a rendered block posts', () => {
	it('saves a block nobody touched without the three keys', () => {
		// The strongest statement of the rule: the markup the reader sees, posted
		// as a browser posts it, through the real parser — and the saved block has
		// no look, width or height in it.
		const fields = posted(page({ key: 'lead', style: 'lead', max: 1 }, true));
		// The resting option is a value on the wire, so silence has to travel: a
		// form that posted nothing would prove only that a field went missing.
		expect(fields.get('sections.0.blocks.0.look')).toBe(DERIVED);
		expect(fields.get('sections.0.blocks.0.width')).toBe(DERIVED);
		expect(fields.has('sections.0.blocks.0.height')).toBe(false);
		const block = saved({ key: 'lead', style: 'lead', max: 1 }, fields);
		expect(block).toEqual({ key: 'lead', style: 'lead', max: 1, allow_archive: false });
	});

	it('saves the one value the reader picked, and nothing beside it', () => {
		const html = page({ key: 'lead', style: 'lead', max: 1 }, true);
		const fields = posted(html);
		// A reader who ticks Covers replaces the group's answer with that one value.
		fields.set('sections.0.blocks.0.look', 'tile');
		const block = saved({ key: 'lead', style: 'lead', max: 1 }, fields);
		expect(block).toEqual({
			key: 'lead',
			style: 'lead',
			max: 1,
			allow_archive: false,
			look: 'tile'
		});
	});

	it('clears a key the reader returned to the paper', () => {
		const chosen = { key: 'lead', style: 'lead', max: 1, look: 'tile' } as Block;
		const fields = posted(page(chosen, true));
		expect(fields.get('sections.0.blocks.0.look')).toBe('tile');
		// Resetting ticks the resting option, which posts `derived`.
		fields.set('sections.0.blocks.0.look', DERIVED);
		const block = saved(chosen, fields);
		expect(block).toEqual({ key: 'lead', style: 'lead', max: 1, allow_archive: false });
	});
});
