import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { PaperOverview } from '../../../../lib/paper/types';
import Page from './+page.svelte';

const overview: PaperOverview = {
	paper: { id: 'paper-1', name: 'The Daily Tea' },
	sources: [],
	tags: [],
	catalog: [],
	plugins: [],
	providers: [],
	connections: [],
	notice: null,
	job: null,
	latest: null,
	error: null
};

describe('the paper sources route', () => {
	it('posts actions to the paper slug path', () => {
		const html = render(Page, {
			props: { data: overview as never, form: null, params: { slug: 'paper one' } }
		}).body;
		expect(html).toContain('action="/papers/paper%20one/sources?/generate"');
		expect(html).toContain('action="/papers/paper%20one/sources?/addSource"');
	});
});
