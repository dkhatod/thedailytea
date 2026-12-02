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
	summary: {
		total: 2, in_paper: 0, changed: 0, failing: 0, quiet: 0, by_desk: [], by_kind: []
	},
	memory: { placed: 41, opened: 6, editions: 14 },
	view: 'paper',
	q: '',
	scope: 'paper',
	desks: [{ id: 'news', name: 'News', format: 'briefing', sources: 0 }],
	latest: 2,
	next_name: null,
	next_id: null
};

const page = () => render(Page, { props: { data, form: null, params: { slug: 'paper' } } }).body;

describe('the v5 paper settings page', () => {
	it('shows arrival, generated sections and the Look gallery', () => {
		const html = page();
		expect(html).toContain('When your paper arrives');
		expect(html).toContain('Sections of your paper');
		expect(html).toContain('>Look<');
		expect(html).toContain('The Daily Tea');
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
});
