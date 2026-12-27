import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Page from './+page.svelte';
import type { LibrarySource, PaperSettingsData } from '../../../../lib/settingsV5/types';

const source = (over: Partial<LibrarySource> = {}): LibrarySource => ({
	id: 'src-1',
	name: 'The Long Take',
	alias: null,
	in_paper: true,
	desk: 'news',
	treatment: null,
	muted: false,
	kinds: ['article'],
	tags: ['Film'],
	health: 'ok',
	failing: false,
	quiet: false,
	changed: false,
	...over
});

const data: Omit<PaperSettingsData, 'next_name' | 'next_id'> & { next_name: null; next_id: null; tab: string; desk: string } = {
	slug: 'paper',
	paperName: 'After Hours',
	                                                                      
	days: [1, 2, 3, 6, 7],
	time: '06:30',
	timezone: 'America/New_York',
	sources: [source()],
	deskRows: [
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false },
		{ desk_id: 'world', name: 'World', room: 'usual', hidden: false, position: null, parent: 'news', default_hidden: false, stated: false }
	],
	summary: {
		total: 1, in_paper: 1, changed: 0, failing: 0, quiet: 0, by_desk: [], by_kind: []
	},
	memory: { placed: 41, opened: 6, editions: 14 },
	view: 'paper',
	q: '',
	scope: 'paper',
	latest: 2,
	next_name: null,
	next_id: null,
	tab: 'following',
	desk: 'all'
};

const page = (over: Partial<typeof data> = {}) =>
	render(Page, { props: { data: { ...data, ...over, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;

describe('the paper settings page (reading-nook surface)', () => {
	it('shows the shelf tree, masthead and Following list on first paint', () => {
		const html = page();
		expect(html).toContain('After Hours');
		expect(html).toContain('Add source');
		expect(html).toContain('Following');
		expect(html).toContain('Settings');
		expect(html).toContain('Inbox');
		expect(html).toContain('>News<');
		                                                                    
		expect(html).not.toContain('>World<');
		expect(html).toContain('The Long Take');
	});

	it('counts the section band and keeps section actions out of the Inbox', () => {
		const html = page();
		expect(html).toContain('1</b> source');
		expect(html).not.toContain('Section settings');
	});

	it('reads as empty before anything is followed', () => {
		const html = page({ sources: [] });
		expect(html).toContain('Nothing followed yet');
	});

	it('converts ISO Sunday (7) for the surface without losing the day', () => {
		                                                                   
		                                                            
		const html = page();
		expect(html).toContain('aria-label="Sunday"');
		expect(html).toContain('aria-pressed="true"');
	});
});
