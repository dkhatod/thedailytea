import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Page from './+page.svelte';
import type { PaperSettingsData } from '../../../../lib/settingsV5/types';

const data: PaperSettingsData = {
	slug: 'paper',
	paperName: 'The Daily Tea',
	days: [1, 2, 3, 4, 5],
	time: '07:00',
	timezone: 'America/New_York',
	sources: [],
	deskRows: [
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false }
	],
	summary: {
		total: 2, in_paper: 0, changed: 0, failing: 0, quiet: 0, by_desk: [], by_kind: []
	},
	memory: { placed: 41, opened: 6, editions: 14 },
	view: 'paper',
	q: '',
	scope: 'paper',
	latest: 2,
	next_name: null,
	next_id: null,
	quickAdd: { catalog: [], plugins: [], providers: null, connections: null }
};

const page = () => render(Page, { props: { data: { ...data, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;

describe('the v5 paper settings page', () => {
	it('shows arrival, generated sections and the Look gallery', () => {
		const html = page();
		expect(html).toContain('When your paper arrives');
		expect(html).toContain('>Sections<');
		expect(html).toContain('Generate now');
		expect(html).toContain('>Look<');
		expect(html).toContain('The Daily Tea');
		expect(html).toContain('Articles from your sources');
		expect(html).toContain('>Showroom<');
	});

	it('labels controls with no store instead of pretending to save them', () => {
		const html = page();
		expect(html).toContain('Not saved yet');
		expect(html).toContain('aria-disabled="true"');
	});

	it('keeps a plain form path for days, time and source choices', () => {
		const html = page();
		expect(html).toContain('type="time"');
		expect(html).toContain('name="day"');
		expect(html).toContain('action="?/save"');
	});

	it('states memory counts behind More', () => {
		expect(page()).toContain('This paper remembers 41 stories from its last 14 editions. You opened 6.');
	});

	it('does not claim hydration before the browser mounts it', () => {
		expect(page()).not.toContain('data-hydrated');
	});
});

it('does not imply automatically filed stories require an assigned source', () => {
	const html = render(Page, { props: { data: { ...data, deskRows: [{ desk_id: 'listening', name: 'Listening', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false }], sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;
	expect(html).toContain('No sources assigned');
	expect(html).toContain('Stories may be filed here automatically');
});

it('names automatically placed sources as observed in the last edition', () => {
	const html = render(Page, { props: { data: { ...data, deskRows: [{ desk_id: 'listening', name: 'Listening', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false, recent_sources: ['Switched On Pop'] }], sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;
	expect(html).toContain('Seen in the last edition');
	expect(html).toContain('Switched On Pop');
	expect(html).not.toContain('No sources assigned');
});

it('puts source addition on main sections, not nested topics', () => {
	const deskRows = [
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false },
		{ desk_id: 'topic-space', name: 'Space', room: 'usual', hidden: false, position: null, parent: 'news', default_hidden: false, stated: false }
	];
	const html = render(Page, { props: { data: { ...data, deskRows, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;
	expect(html).toContain('aria-label="Add source to News"');
	expect(html).not.toContain('aria-label="Add source to Space"');
});

it('keeps add-source routing separate from generated rows and preserves no-source behaviour', () => {
	const deskRows = [
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false },
		{ desk_id: 'practical', name: 'Practical', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false },
		{ desk_id: 'local', name: 'Local', room: 'usual', hidden: false, position: null, parent: null, default_hidden: false, stated: false }
	];
	const html = render(Page, { props: { data: { ...data, deskRows, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;
	expect(html).toContain('Articles from your sources');
	expect(html).toContain('Recipes and how-tos, with steps');
	expect(html).toContain('Events near you');
	expect(html).toContain('aria-label="Add source to News"');
	expect(html).toContain('setup=google_news');
	expect(html).toContain('aria-label="Add source to Local"');
	expect(html).toContain('setup=all_events');
	expect(html).not.toContain('aria-label="Add source to Practical"');
	expect(html).toContain('No sources assigned');
	expect(html).toContain('Stories may be filed here automatically');
});

it('names the destination of each section add-source link for assistive technology', () => {
	const html = render(Page, { props: { data: { ...data, deskRows: [{ desk_id: 'listening', name: 'Listening', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false }], sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;
	expect(html).toContain('aria-label="Add source to Listening"');
});
