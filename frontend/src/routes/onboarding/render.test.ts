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
		feed_url: 'https://platformer.news/feed',
			plugin_id: 'substack'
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

	it('shows a checked source selector within the create form', () => {
		const body = html(welcome);
		expect(body).toContain('action="?/addSource"');
		expect(body).toContain('Paste a link');
		expect(body).toContain('Choose your sources');
		expect(body).toMatch(/name="selected_source"[^>]*value="s-1"[^>]*checked/);
		expect(body).toContain('name="shown_source"');
		expect(body).not.toContain('action="?/removeSource"');
	});

	it('keeps an unchecked source unchecked after a failed build', () => {
		const body = html(welcome, { action: 'createPaper', message: 'Try again.', selectedSources: [] });
		expect(body).toMatch(/name="selected_source"[^>]*value="s-1"/);
		expect(body).not.toMatch(/name="selected_source"[^>]*value="s-1"[^>]*checked/);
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

	it('renders the setup card inline for a platform link', () => {
		const plugin = {
			id: 'youtube',
			name: 'YouTube',
			version: '1.0.0',
			config_schema: { type: 'object', properties: { url: { type: 'string', readOnly: true } } }
		};
		const body = html({
			...welcome,
			openSetup: plugin,
			setupLink: 'https://www.youtube.com/@veritasium'
		});
		expect(body).toContain('Set up YouTube');
		expect(body).toContain('https://www.youtube.com/@veritasium');
		expect(body).toContain('action="?/setupSource"');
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
