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
	sectionsConfig: {
		rooms: ['less', 'usual', 'more'],
		sections: [
			{
				id: 'news', name: 'News', parent: null, position: 0, hidden: false, room: 'usual', origin: 'style',
				intent: { emphasis: 'image_first' }, mode: 'derived',
				constraints: {
					allowed_capabilities: null, required_capabilities: [], forbidden: [], assignments: [],
					featured_source: null, optional: [], palette_from: null, obligations: [], require: []
				},
				priority: 0, cap: null, fallback: false
			},
			{
				id: 'world', name: 'World', parent: 'news', position: 0, hidden: false, room: 'usual', origin: 'style',
				intent: { emphasis: 'image_first' }, mode: 'derived',
				constraints: {
					allowed_capabilities: null, required_capabilities: [], forbidden: [], assignments: [],
					featured_source: null, optional: [], palette_from: null, obligations: [], require: []
				},
				priority: 0, cap: null, fallback: false
			}
		],
		routes: [],
		graph: { groups: [], relations: [] }
	},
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

const pageHead = (over: Partial<typeof data> = {}) =>
	render(Page, { props: { data: { ...data, ...over, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).head;

describe('the paper settings page (reading-nook surface)', () => {
	it('names the paper in the document title with a description', () => {
		const head = pageHead();
		expect(head).toContain('<title>After Hours · Settings · The Daily Tea</title>');
		expect(head).toMatch(/<meta name="description" content="[^"]+"/);
	});

	it('opens the Settings pane when the route names no other tab', () => {
		const html = page({ tab: 'settings' });
		expect(html).toMatch(/<button[^>]*data-tab="settings"[^>]*aria-selected="true"/);
		expect(html).toMatch(/<button[^>]*data-tab="following"[^>]*aria-selected="false"/);
		expect(html).not.toMatch(/<section id="pane-settings"[^>]*hidden/);
		expect(html).toContain('Where stories would print');
	});

	it('keeps the Following list selected when the tab asks for it', () => {
		const html = page({ tab: 'following' });
		expect(html).toMatch(/<button[^>]*data-tab="following"[^>]*aria-selected="true"/);
		expect(html).toMatch(/<section id="pane-following"[^>]*>/);
		expect(html).not.toMatch(/<section id="pane-following"[^>]*hidden/);
	});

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

	it('offers the paper-owned routing preview on the Settings tab', () => {
		const html = page();
		expect(html).toContain('Where stories would print');
		expect(html).toContain('Preview routing');
	});

	it('converts ISO Sunday (7) for the surface without losing the day', () => {
		                                                                   
		                                                            
		const html = page();
		expect(html).toContain('aria-label="Sunday"');
		expect(html).toContain('aria-pressed="true"');
	});
});
