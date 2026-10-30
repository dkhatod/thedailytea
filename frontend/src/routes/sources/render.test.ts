import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { Source, StarterSource } from '../../lib/paper/types';
import Home from './+page.svelte';

const PAPER = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

const CATALOG: StarterSource[] = [
	{
		alias: 'platformer',
		name: 'Platformer',
		genre: 'technology',
		feed_url: 'https://platformer.news/feed'
	}
];

const SOURCE: Source = {
	id: 's-1',
	alias: 'platformer',
	name: 'Platformer',
	plugin_id: 'rss',
	feed_url: 'https://platformer.news/feed',
	health: 'ok',
	last_run_status: 'ok',
	last_run_error: null,
	last_run_at: '2026-10-23T10:00:00Z',
	last_success_at: '2026-10-23T10:00:00Z'
};

/** The server-rendered HTML of home: what a reader without JavaScript gets. */
function html(
	latest: { id: string; number: number; item_count: number } | null,
	sources: Source[] = [],
	form: object | null = null
): string {
	return render(Home, {
		props: {
			data: {
				paper: { id: PAPER, name: 'My Tea' },
				sources,
				catalog: CATALOG,
				job: null,
				latest,
				error: null,
				openSettings: null,
				settingsError: null
			},
			form: form as never,
			params: {}
		}
	}).body.replace(/\s+/g, ' ');
}

describe('the sources overview', () => {
	it('keeps source-management actions on Sources', () => {
		const body = html(null);
		for (const action of ['addSource', 'generate', 'logout']) {
			expect(body).toContain(`action="/sources?/${action}"`);
		}
		expect(body).not.toContain('action="/home');
	});
	it('keeps fetch now and remove on Sources too', () => {
		const body = html(null, [SOURCE]);
		for (const action of ['fetchNow', 'removeSource']) {
			expect(body).toContain(`action="/sources?/${action}"`);
		}
	});
	it('links the edition to its reader page', () => {
		const body = html({ id: 'e-1', number: 3, item_count: 5 });
		expect(body).toContain(`href="/papers/${PAPER}/editions/3"`);
	});
});

describe('the source manager', () => {
	it('lists each source with its status, last successful fetch and actions', () => {
		const body = html(null, [SOURCE]);
		expect(body).toContain('Platformer');
		expect(body).toContain('platformer.news');
		expect(body).toContain('>OK<');
		expect(body).toContain('Last successful fetch');
		expect(body).toContain('Fetch now');
		expect(body).toContain('href="/sources?settings=s-1"');
		expect(body).toContain('action="/sources?/removeSource"');
	});

	it('says Never and Not fetched for a source that has not worked yet', () => {
		const body = html(null, [
			{
				...SOURCE,
				health: 'unknown',
				last_run_status: null,
				last_success_at: null
			}
		]);
		expect(body).toContain('Not fetched');
		expect(body).toContain('Never');
		expect(body).not.toContain('Last error');
	});

	it('explains a failure under its row and keeps the last success', () => {
		const body = html(null, [
			{
				...SOURCE,
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'timeout'
			}
		]);
		expect(body).toContain('Retrying');
		expect(body).toContain(
			'Last error: Timed out. It will be tried again before your next edition.'
		);
	});

	it('confirms before removing, and says past editions are kept', () => {
		const body = html(null, [SOURCE]);
		expect(body).toContain('Its posts will not appear in your next edition.');
		expect(body).toContain('Editions you already have are not changed.');
	});

	it('offers a From choice and a searchable Add field with the catalog', () => {
		const body = html(null);
		expect(body).toContain('<option value="substack"');
		expect(body).toContain('<option value="feed"');
		expect(body).toContain('list="starter-sources"');
		expect(body).toContain('<option value="Platformer">technology</option>');
	});

	it('shows the add error and keeps what was typed', () => {
		const body = html(null, [], {
			action: 'addSource',
			message: 'That is not a source we can follow.',
			from: 'feed',
			source: 'ftp://nope'
		});
		expect(body).toContain('That is not a source we can follow.');
		expect(body).toContain('value="ftp://nope"');
	});

	it('adds no extra row after a fetch that finished on a healthy source', () => {
		const body = html(null, [SOURCE], { action: 'fetchNow', id: 's-1', finished: true });
		expect(body).not.toContain('Still fetching.');
		expect(body).not.toContain('colspan="4"');
	});

	it('shows a message under the row whose Fetch now did not finish', () => {
		const body = html(null, [SOURCE], {
			action: 'fetchNow',
			id: 's-1',
			finished: false
		});
		expect(body).toContain('Still fetching.');
	});
});
