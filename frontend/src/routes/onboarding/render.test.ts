import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { Source, SourceCatalogItem } from '../../lib/paper/types';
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

const CATALOG: SourceCatalogItem[] = [
	{
		id: 'platformer',
		name: 'Platformer',
		topic: 'technology',
		description: 'Technology and the platforms that shape it.',
		url: 'https://platformer.news',
		plugin_id: 'substack',
		type_label: 'Substack',
		added_to_paper: false,
		source_id: null
	}
];

function html(data: object, form: object | null = null): string {
	return render(Onboarding, {
		props: { data: data as never, form: form as never, params: {} }
	}).body.replace(/\s+/g, ' ');
}

const welcome = { stage: 'welcome', paper: PAPER, sources: [SOURCE], catalog: CATALOG, plugins: [] };

describe('setup, before the first edition', () => {
	it('shows the paper and its linked sources', () => {
		const body = html(welcome);
		expect(body).toContain('Ada Daily Tea');
		expect(body).toContain('Platformer');
		expect(body).toContain('platformer.news');
	});

	it('offers metadata-only suggestions as explicit add actions, never prechecked', () => {
		const body = html(welcome);
		expect(body).toContain('action="?/addSuggestion"');
		expect(body).toContain('name="suggestion_id" value="platformer"');
		expect(body).toContain('Add only the suggested or custom sources you want');
		expect(body).not.toContain('Choose your sources');
		expect(body).not.toContain('selected_source');
		expect(body).not.toContain('checked');
	});

	it('builds the first edition from a single button', () => {
		const body = html(welcome);
		expect(body).toContain('action="?/createPaper"');
		expect(body).toContain('Create my paper');
		expect(body).toContain('href="/sources"');
	});

	it('says so when the first edition could not be started', () => {
		const body = html(welcome, { action: 'createPaper', message: 'Add at least one source.' });
		expect(body).toContain('Add at least one source.');
	});

	it('renders no progress card once the edition is being built', () => {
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
