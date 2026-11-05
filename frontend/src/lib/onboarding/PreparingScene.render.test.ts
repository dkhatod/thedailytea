import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PreparingScene from './PreparingScene.svelte';
import { BOT, TOP_FILL, surfY } from './pour';
import { workFor, type SourceRun } from './work';

/**
 * The scene is what the server sends for the whole build: the reader sees the
 * pour on the first paint, not a progress card that hydration later replaces.
 * These assertions are on that server HTML.
 */

const READER = '/papers/p/editions/1';
const fresh: SourceRun = { last_run_status: null, last_run_at: null };
const done: SourceRun = { last_run_status: 'ok', last_run_at: '2026-10-31T07:00:00Z' };
const live: SourceRun = { last_run_status: 'running', last_run_at: '2026-10-31T07:00:00Z' };

function html(work: ReturnType<typeof workFor>, phase: 'steeping' | 'ready' = 'steeping', reduced = false): string {
	return render(PreparingScene, {
		props: { phase, work, target: phase === 'ready' ? READER : null, reduced }
	}).body.replace(/\s+/g, ' ');
}

describe('the preparing scene, server-rendered', () => {
	it('pours while the worker fetches, with the real count and no percentage', () => {
		const body = html(workFor('running', [done, done, live, fresh]));

		expect(body).toContain('Steeping your first paper');
		expect(body).toContain('Fetching 2 of 4 sources');
		// A percentage would be an estimate; the scene prints what it knows.
		// (The SVG filter carries `%` in its bounds, so read the words.)
		expect(body.replace(/<[^>]+>/g, ' ')).not.toContain('%');
		expect(body).not.toContain('role="progressbar"');
		// The rule carries the same fraction the words do.
		expect(body).toContain('--fill: 0.5');
	});

	it('fills the cup at the level the count proves, before any script runs', () => {
		const body = html(workFor('running', [done, done, fresh, fresh]));
		// A half-fetched paper is a half-full cup on the very first paint: the tea
		// surface is where the same surfY() the animation uses puts it.
		const y = Number(/y="([\d.]+)"\s+height="[\d.]+"\s+fill="url\(#pour-tea\)"/.exec(body)?.[1]);
		const expected = surfY(workFor('running', [done, done, fresh, fresh]).target);
		expect(y).toBeCloseTo(expected, 0);
		expect(y).toBeLessThan(BOT);
		expect(y).toBeGreaterThan(TOP_FILL);
	});

	it('goes indeterminate instead of guessing once the count runs out', () => {
		const body = html(workFor('running', [done, done]));

		expect(body).toContain('Composing the page');
		expect(body).toContain('indeterminate');
	});

	it('lands the pour and offers the reader a way in without JavaScript', () => {
		const body = html(workFor('succeeded', []), 'ready');

		expect(body).toContain('Your paper is ready.');
		expect(body).toContain(`href="${READER}"`);
		expect(body).toContain('Open your paper');
		expect(body).not.toContain('indeterminate');
	});

	it('keeps a still cup for reduced motion, with the words doing the telling', () => {
		const body = html(workFor('running', [done, fresh, fresh, fresh]), 'steeping', true);

		expect(body).toMatch(/class="preparing-scene[^"]*reduced/);
		expect(body).toContain('Steeping your first paper');
	});

	it('tells a reader without JavaScript that the build is still running', () => {
		const body = html(workFor('running', [fresh, fresh]));
		expect(body).toContain('<noscript');
		expect(body).toContain('still being prepared');
	});
});
