import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Home from './+page.svelte';

const PAPER = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

/** The server-rendered HTML of home: what a reader without JavaScript gets. */
function html(latest: { id: string; number: number; item_count: number } | null): string {
	return render(Home, {
		props: {
			data: {
				paper: { id: PAPER, name: 'My Tea' },
				sources: [],
				job: null,
				latest,
				error: null,
				openSettings: null,
				settingsError: null
			},
			form: null,
			params: {}
		}
	}).body;
}

describe('the sources overview', () => {
	it('links Home and Sources and keeps source-management actions on Sources', () => {
		const body = html(null);
		expect(body).toContain('href="/home"');
		expect(body).toMatch(/href="\/sources"[^>]*aria-current="page"/);
		for (const action of ['addSubstack', 'generate', 'logout']) {
			expect(body).toContain(`action="/sources?/${action}"`);
		}
		expect(body).not.toContain('action="/home');
	});
	it('links the edition to its reader page', () => {
		const body = html({ id: 'e-1', number: 3, item_count: 5 });
		expect(body).toContain(`href="/papers/${PAPER}/editions/3"`);
	});
});
