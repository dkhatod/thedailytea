/**
 * The live desk's loop: one read, then many answers, with the newest edit winning.
 *
 * These tests hold the network still and drive time by hand, because the whole
 * point of the desk is that a keystroke never waits for a page.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { RecipeDesk } from './live.svelte';
import type { FieldPick, RecipeConfig } from './recipe';

const PAGE = {
	token: 'tab-1',
	live: true,
	page_url: 'https://example.com/news',
	status: 200,
	mode: 'http',
	fetched_at: '2026-11-09T00:00:00Z',
	elapsed_ms: 640,
	bytes: 20_000,
	items: [
		{
			selector: 'article',
			count: 12,
			sample: 'First story',
			fragile: false,
			reason: { code: 'repeated_blocks', params: { count: 12, text_chars: 120 } }
		}
	]
};

const ANSWER = {
	token: 'tab-1',
	page_url: 'https://example.com/news',
	status: 200,
	mode: 'http',
	fetched_at: '2026-11-09T00:00:00Z',
	elapsed_ms: 3,
	item_count: 1,
	page_item_count: 12,
	items: [
		{
			title: 'First story',
			url: 'https://example.com/first',
			body_text: 'Body',
			summary: '',
			author: 'Ada',
			published_at: '2026-11-09',
			image: '',
			found: { title: true, url: true }
		}
	],
	fields: ['title', 'url'],
	field_status: { title: { matched: 12, total: 12 }, url: { matched: 12, total: 12 } },
	outline: {
		items: PAGE.items,
		fields: {
			title: [
				{
					key: 'title',
					selector: 'h2 a',
					attr: null,
					html: false,
					sample: 'First story',
					matched: 12,
					sampled: 12,
					reason: { code: 'role_match', params: { matched: 12, sampled: 12 } }
				}
			]
		}
	}
};

const TITLE_PICK: FieldPick = {
	key: 'title',
	selector: 'h2 a',
	attr: null,
	html: false,
	sample: 'First story',
	matched: 12,
	sampled: 12,
	fragile: false,
	reason: { code: 'role_match', params: { matched: 12, sampled: 12 } }
};

const CONFIG: RecipeConfig = {
	url: 'https://example.com/news',
	items: 'article',
	mode: 'http',
	limit: 50,
	fields: {
		title: { selector: 'h2 a', required: true },
		url: { selector: 'h2 a', attr: 'href', required: true }
	}
};

type Reply = { status: number; body: unknown };

function router(replies: { inspect: Reply[]; probe: Reply[] }) {
	const calls: { path: string; body: Record<string, unknown> }[] = [];
	const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
		const body = init?.body ? JSON.parse(String(init.body)) : {};
		calls.push({ path, body });
		const queue = path.includes('inspect') ? replies.inspect : replies.probe;
		const reply = queue.length > 1 ? queue.shift()! : queue[0];
		return {
			ok: reply.status < 400,
			status: reply.status,
			json: async () => reply.body
		} as Response;
	});
	vi.stubGlobal('fetch', fetchMock);
	return calls;
}

const ok = (body: unknown): Reply => ({ status: 200, body });

function desk(config: RecipeConfig = CONFIG): RecipeDesk {
	return new RecipeDesk({ ...config, fields: { ...config.fields } });
}

describe('the recipe desk', () => {
	beforeEach(() => {
		vi.useFakeTimers();
	});
	afterEach(() => {
		vi.useRealTimers();
		vi.unstubAllGlobals();
	});

	it('reads the page once and asks it once', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		expect(calls.map((call) => call.path)).toEqual([
			'/api/recipes/inspect',
			'/api/recipes/probe'
		]);
		expect(live.token).toBe('tab-1');
		expect(live.pageItemCount).toBe(12);
		expect(live.fieldStatus.title).toEqual({ matched: 12, total: 12 });
		expect(live.candidates[0].selector).toBe('article');
		expect(live.error).toBeNull();
	});

	it('asks the open page again when the recipe changes, once per pause', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		const after = calls.length;

		live.setField('title', { selector: 'h2' });
		live.changed();
		live.setField('title', { selector: 'h2 a' });
		live.changed();
		live.setField('title', { selector: 'h2 a, h3 a' });
		live.changed();
		expect(calls.length).toBe(after);

		await vi.advanceTimersByTimeAsync(240);
		expect(calls.length).toBe(after + 1);
		expect(calls.at(-1)?.body.recipe).toMatchObject({
			items: 'article',
			fields: { title: { selector: 'h2 a, h3 a' } }
		});
	});

	it('never reads the page again just because a selector changed', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		live.setField('title', { selector: 'h3' });
		live.changed();
		await vi.advanceTimersByTimeAsync(240);
		expect(calls.filter((call) => call.path.includes('inspect')).length).toBe(1);
	});

	it('re-reads once when the page closed under it', async () => {
		const calls = router({
			inspect: [ok(PAGE)],
			probe: [{ status: 410, body: { code: 'page_expired', detail: 'gone' } }, ok(ANSWER)]
		});
		const live = desk();
		await live.read();
		expect(calls.filter((call) => call.path.includes('inspect')).length).toBe(2);
		expect(live.token).toBe('tab-1');
		expect(live.items).toHaveLength(1);
	});

	it('keeps the last good answer when a selector breaks', async () => {
		router({
			inspect: [ok(PAGE)],
			probe: [
				ok(ANSWER),
				{ status: 422, body: { code: 'preview_failed', detail: 'parse_error: invalid selector' } }
			]
		});
		const live = desk();
		await live.read();
		live.setField('title', { selector: 'h2[' });
		live.changed();
		await vi.advanceTimersByTimeAsync(240);
		expect(live.items).toHaveLength(1);
		expect(live.error).toContain('not valid CSS');
	});

	it('takes a suggestion as the recipe, and asks at once', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		live.pickField('title', TITLE_PICK);
		await vi.advanceTimersByTimeAsync(0);
		expect(live.config.fields.title.selector).toBe('h2 a');
		expect(live.config.fields.title.required).toBe(true);
		expect(calls.at(-1)?.body.recipe).toMatchObject({ fields: { title: { selector: 'h2 a' } } });
	});

	it('never drops a field the API requires', async () => {
		router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		live.toggleField('title', false);
		expect(live.config.fields.title).toBeDefined();
		live.toggleField('author', true);
		expect(live.config.fields.author).toEqual({ selector: '', required: false });
		live.toggleField('author', false);
		expect(live.config.fields.author).toBeUndefined();
	});

	it('asks for fresh suggestions when the item selector changes', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		live.setPage({ items: 'div.card' });
		live.changed();
		await vi.advanceTimersByTimeAsync(240);
		expect(calls.at(-1)?.body.outline).toBe(true);
	});

	it('runs an edit that arrived while a probe was in flight', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();

		// Hold the first probe open so the next edit lands mid-flight.
		let release = () => {};
		const held = new Promise<void>((resolve) => (release = resolve));
		const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
			calls.push({ path, body: init?.body ? JSON.parse(String(init.body)) : {} });
			if (path.includes('probe')) await held;
			return { ok: true, status: 200, json: async () => ANSWER } as Response;
		});
		vi.stubGlobal('fetch', fetchMock);

		const first = live.now();
		live.setField('title', { selector: 'h3' });
		live.changed();
		await vi.advanceTimersByTimeAsync(240);
		release();
		await first;
		await vi.advanceTimersByTimeAsync(240);

		const probes = calls.filter((call) => call.path.includes('probe'));
		expect(probes.at(-1)?.body.recipe).toMatchObject({
			fields: { title: { selector: 'h3' } }
		});
	});

	it('stops answering when the address changes, and says why', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk();
		await live.read();
		const before = calls.length;

		live.setPage({ url: 'https://elsewhere.example/' });
		live.changed();
		await vi.advanceTimersByTimeAsync(240);

		expect(live.stale).toBe(true);
		expect(calls.length).toBe(before);
	});

	it('explains a wall in words a reader can act on', async () => {
		router({
			inspect: [{ status: 422, body: { code: 'preview_failed', detail: 'auth_required: http 403' } }],
			probe: [ok(ANSWER)]
		});
		const live = desk();
		await live.read();
		expect(live.status).toBe('failed');
		expect(live.error).toContain('rendered page');
	});

	it('says so when the address is empty instead of asking the API', async () => {
		const calls = router({ inspect: [ok(PAGE)], probe: [ok(ANSWER)] });
		const live = desk({ ...CONFIG, url: '' });
		await live.read();
		expect(calls).toHaveLength(0);
		expect(live.error).toContain('page address');
	});
});
