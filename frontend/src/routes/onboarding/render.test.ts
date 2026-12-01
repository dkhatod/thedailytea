import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { Source, StarterSource } from '../../lib/paper/types';
import Onboarding from './+page.svelte';

const PAPER = { id: '3c865e07-e43b-4504-a476-47fec4ec9b8a', name: 'Ada Daily Tea' };

const SOURCE: Source = {
	id: 's-1',
	alias: 'platformer',
	name: 'Platformer',
	plugin_id: 'rss',
	tags: ['substack'],
	channels: [],
	feed_url: 'https://platformer.news/feed',
	health: 'unknown',
	last_run_status: null,
	last_run_error: null,
	last_run_error_detail: null,
	last_run_at: null,
	last_success_at: null,
	last_run_items: null
};

const CATALOG: StarterSource[] = [
	{
		alias: 'platformer',
		name: 'Platformer',
		genre: 'technology',
		description: 'Technology and the platforms that shape it.',
		feed_url: 'https://platformer.news/feed'
	}
];

/** The server-rendered HTML of setup: what a reader without JavaScript gets. */
function html(data: object, form: object | null = null): string {
	return render(Onboarding, {
		props: { data: data as never, form: form as never, params: {} }
	}).body.replace(/\s+/g, ' ');
}

const OWN: Source = { ...SOURCE, id: 's-2', alias: 'hn', name: 'Hacker News', feed_url: 'https://hnrss.org/frontpage' };
const SCHEDULE = { days: [1, 2, 3, 4, 5], time: '07:00', timezone: 'America/New_York', next_compose_at: '2026-12-02T12:00:00Z' };
const PLACES = {
	sources: { key: 'sources', label: 'Sources', number: 1, total: 3, back: null, next: 'delivery' },
	delivery: { key: 'delivery', label: 'Delivery', number: 2, total: 3, back: 'sources', next: 'review' },
	review: { key: 'review', label: 'Review', number: 3, total: 3, back: 'delivery', next: null }
} as const;

function step(key: keyof typeof PLACES, over: object = {}) {
	return {
		stage: 'welcome',
		step: key,
		place: PLACES[key],
		paper: PAPER,
		sources: [SOURCE],
		schedule: SCHEDULE,
		catalog: CATALOG,
		plugins: [],
		providers: null,
		connections: null,
		notice: null,
		setupPlugin: null,
		setupLink: '',
		...over
	};
}

describe('setup, before the first edition', () => {
	it('opens on the sources step, numbered honestly', () => {
		const body = html(step('sources'));
		expect(body).toContain('Setting up Ada Daily Tea · Step 1 of 3');
		expect(body).toContain('Pick what goes in your paper');
		expect(body).toContain('aria-current="step"');
	});

	it('shows each starter as a card that says what it is', () => {
		const body = html(step('sources'));
		expect(body).toContain('Platformer');
		expect(body).toContain('Substack newsletter · platformer.news');
		expect(body).toContain('Technology and the platforms that shape it.');
		expect(body).toContain('action="?step=sources&amp;/removeSource"');
	});

	it('offers a removed starter back, and lists sources the reader added', () => {
		const body = html(step('sources', { sources: [OWN] }));
		expect(body).toContain('Add back');
		expect(body).toContain('Hacker News');
		expect(body).toContain('Added by you');
		expect(body).toContain('Your paper has 1 source.');
	});

	it('has none of the source manager’s tools', () => {
		const body = html(step('sources'));
		expect(body).not.toContain('action="?/fetchNow"');
		expect(body).not.toContain('Not fetched');
		expect(body).not.toContain('href="/sources"');
	});

	it('offers the Sources page’s own add panel behind Other sources, coming back to this step', () => {
		const body = html(step('sources'));
		expect(body).toContain('Other sources');
		expect(body).toContain('class="panel');
		expect(body).toContain('Paste a link');
		expect(body).toContain('name="return_to" value="/onboarding?step=sources"');
	});

	it('says plainly when the paper has no sources yet', () => {
		expect(html(step('sources', { sources: [] }))).toContain('Your paper has no sources yet.');
	});

	it('asks when the paper arrives, with the signup timezone shown and not asked again', () => {
		const body = html(step('delivery'));
		expect(body).toContain('When should it arrive?');
		expect(body).toContain('action="?step=delivery&amp;/saveDelivery"');
		expect(body).toContain('value="07:00"');
		expect(body).toContain('America/New_York');
		expect(body).not.toContain('<select');
		// Weekdays start checked, the weekend does not.
		expect(body.match(/name="day" value="\d" checked/g)?.length).toBe(5);
	});

	it('reviews what the paper will be made from, with a way back to each', () => {
		const body = html(step('review'));
		expect(body).toContain('Ready to make your first paper');
		expect(body).toContain('Weekdays at 7:00 AM');
		expect(body).toContain('href="/onboarding?step=sources"');
		expect(body).toContain('href="/onboarding?step=delivery"');
		expect(body).toContain('Make my paper');
		expect(body).not.toContain('Skip setup');
	});

	it('lets every other step skip straight to the paper', () => {
		for (const key of ['sources', 'delivery'] as const) {
			const body = html(step(key));
			expect(body).toContain('Skip setup and make my paper');
			expect(body).toContain(`action="?step=${key}&amp;/createPaper"`);
		}
	});

	it('says so when the first edition could not be started', () => {
		const body = html(step('review'), { action: 'createPaper', message: 'Try again soon.' });
		expect(body).toContain('Try again soon.');
	});

	it('renders no progress card once the edition is being built', () => {
		// The preparing scene lives in the root layout and polls on its own; the
		// page used to paint a percent card here, and the reader saw that card for
		// the whole document load before the scene replaced it.
		const body = html({
			stage: 'progress',
			paper: null,
			sources: [],
			catalog: [],
			profileId: PAPER.id,
			jobId: '7',
			job: { status: 'running', error: null },
			reveal: { phase: 'steeping', target: null, work: { stage: 'queued' } }
		});
		expect(body).not.toContain('role="progressbar"');
		expect(body).not.toContain('In progress');
		expect(body).not.toContain('50%');
		expect(body).not.toContain('action="?/addSource"');
	});

	it('renders no ready card either: the scene is the ready screen', () => {
		const body = html({
			stage: 'ready',
			paper: null,
			sources: [],
			catalog: [],
			profileId: PAPER.id,
			jobId: '7',
			job: { status: 'succeeded', error: null },
			readerPath: `/papers/${PAPER.id}/editions/1`,
			reveal: { phase: 'ready', target: `/papers/${PAPER.id}/editions/1`, work: { stage: 'ready' } }
		});
		expect(body).not.toContain('Go to your paper');
		expect(body).not.toContain('role="progressbar"');
	});

	it('keeps a retry for a first edition that failed', () => {
		const body = html({
			stage: 'progress',
			paper: null,
			sources: [],
			catalog: [],
			profileId: PAPER.id,
			jobId: '7',
			job: { status: 'failed', error: null }
		});
		expect(body).toContain('couldn’t finish your first edition');
		expect(body).toContain('action="?/createPaper"');
	});
});
