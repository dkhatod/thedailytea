import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import SourceLookMenu from './SourceLookMenu.svelte';
import type { Appearance } from '#lib/paper/layout.js';

const pinned: Appearance = {
	sectionIndex: 0,
	section: 'Listening',
	blockIndex: 0,
	blockKey: 'podcasts',
	blockLabel: 'Main',
	look: 'row',
	because: 'alias'
};

const byTag: Appearance = {
	sectionIndex: 1,
	section: 'What is on',
	blockIndex: 0,
	blockKey: 'calendar',
	blockLabel: 'Main',
	look: 'agenda',
	because: 'tag'
};

const html = (appearances: Appearance[], result: { message?: string } | null = null) =>
	render(SourceLookMenu, {
		props: {
			appearances,
			sourceId: 'source-1',
			sourceName: 'Spotify daily',
			action: '?settings=source-1&/blockLook',
			result
		}
	}).body;

describe('the source look menu', () => {
	it('names the block that pins the source, and posts the three keys back', () => {
		const page = html([pinned]);
		expect(page).toContain('Appears in');
		expect(page).toContain('Listening');
		expect(page).toMatch(/name="source_id" value="source-1"/);
		expect(page).toMatch(/name="section_index" value="0"/);
		expect(page).toMatch(/name="block_key" value="podcasts"/);
		expect(page).toMatch(/action="\?settings=source-1&amp;\/blockLook"/);
	});

	it('offers Automatic first and marks the look the block chose', () => {
		const page = html([pinned]);
		const options = [...page.matchAll(/<option value="([a-z]+)"[^>]*>/g)].map((one) => one[1]);
		expect(options[0]).toBe('auto');
		expect(options).toEqual([
			'auto',
			'story',
			'brief',
			'line',
			'row',
			'tile',
			'agenda',
			'contents'
		]);
		expect(page).toMatch(/<option value="row"[^>]*selected/);
	});

	it('shows a tag-routed block as a note, with no form to change it', () => {
		const page = html([byTag]);
		expect(page).toContain('What is on');
		expect(page).toContain('because a tag routes it');
		expect(page).not.toMatch(/name="block_key"/);
	});

	it('says so in one line when no block names the source yet', () => {
		const page = html([]);
		expect(page).toContain('Not in a paper yet');
		expect(page).toMatch(/href="\/papers"/);
		// The empty state is a line, not a paragraph: no sentence about sections.
		expect(page).not.toContain('Add it to a section');
	});

	it('reports the save in the card, not as a page-wide banner', () => {
		expect(html([pinned], { message: 'Listening now prints Spotify daily as List with pictures.' })).toMatch(
			/role="status"/
		);
	});
});
