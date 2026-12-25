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
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false },
		{ desk_id: 'science', name: 'Science', room: 'usual', hidden: false, position: null, parent: 'news', default_hidden: false, stated: false },
		{ desk_id: 'long_reads', name: 'Long reads', room: 'usual', hidden: true, position: null, parent: null, default_hidden: true, stated: false }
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

const page = () =>
	render(Page, { props: { data: { ...data, sourceWorkspace: null }, form: null, params: { slug: 'paper' } } }).body;

describe('the primary construct paper settings room', () => {
	it('sets the direction, cabinet, measuring spine and held-back shelf from real desk rows', () => {
		const html = page();
		expect(html).toContain('data-paper-direction="primary-construct"');
		expect(html).toContain('id="cabinet"');
		expect(html).toContain('Room measure');
		expect(html).toContain('2 of 3 sections shown');
		expect(html).toContain('Held back');
		expect(html).toContain('Long reads');
		expect(html).toContain('Position 1 in the paper');
		expect(html).toContain('Position 2 in the paper');
		expect(html).toContain('Position 3 in the paper');
	});

	it('explains every supported knob with its consequence', () => {
		const html = page();
		expect(html).toContain('moving a section can also change which section claims a story');
		expect(html).toContain('only folds this list and changes nothing in the paper');
		expect(html).toContain('leaves it out of the next edition');
		expect(html).toContain('takes effect with the next edition');
		expect(html).toContain('Look is a preview from the style');
		expect(html).toContain('Choosing a look is not saved yet');
		expect(html).toContain('How this paper grew from what it printed');
		expect(html).toContain('Forget clears what you opened in this paper');
	});

	it('labels unsupported capabilities honestly instead of drawing fake controls', () => {
		const html = page();
		expect(html).toContain('Not built yet');
		expect(html).toContain('Custom sections');
		expect(html).toContain('smart sorting');
		expect(html).not.toContain('New section');
	});

	it('explains the source assignment knobs in the library view', () => {
		const html = render(Page, {
			props: { data: { ...data, view: 'library', sourceWorkspace: null }, form: null, params: { slug: 'paper' } }
		}).body;
		expect(html).toContain('files each source by what it publishes');
		expect(html).toContain('feature candidates first');
		expect(html).toContain('never features them');
		expect(html).toContain('your account keeps it');
	});
});
