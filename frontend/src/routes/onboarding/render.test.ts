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
	feed_url: 'https://platformer.news/feed',
	health: 'unknown',
	last_run_status: null,
	last_run_error: null,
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

const welcome = { stage: 'welcome', paper: PAPER, sources: [SOURCE], catalog: CATALOG };

describe('setup, before the first edition', () => {
	it('shows the default paper with its sources already listed', () => {
		const body = html(welcome);
		expect(body).toContain('Ada Daily Tea');
		expect(body).toContain('Platformer');
		expect(body).toContain('platformer.news');
	});

	it('lets the reader add and remove sources, and fetch one now', () => {
		const body = html(welcome);
		expect(body).toContain('action="?/addSource"');
		expect(body).toContain('action="?/removeSource"');
		expect(body).toContain('action="?/fetchNow"');
		expect(body).toContain('Paste a link');
	});

	it('builds the first edition from a single button', () => {
		const body = html(welcome);
		expect(body).toContain('action="?/createPaper"');
		expect(body).toContain('Create my paper');
		expect(body).toContain('href="/sources"');
	});

	it('says so when the first edition could not be started', () => {
		const body = html(welcome, { action: 'createPaper', message: 'Try again soon.' });
		expect(body).toContain('Try again soon.');
	});

	it('shows progress, with no source manager, once the edition is being built', () => {
		const body = html({
			stage: 'progress',
			paper: null,
			sources: [],
			catalog: [],
			profileId: PAPER.id,
			jobId: '7',
			job: { status: 'running', error: null }
		});
		expect(body).toContain('Your first paper is on its way');
		expect(body).not.toContain('action="?/addSource"');
	});
});
