import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';
import ReplayCompare from './ReplayCompare.svelte';
import {
	REPLAY_CHECK_NAMES,
	REPLAY_STAGE_NAMES,
	compareReplayReceipts,
	viewReplayReceipt
} from './replayLab';

type Receipt = components['schemas']['EditionReplayResponse'];

function receipt(level: 'render' | 'recipe', over: Partial<Receipt> = {}): Receipt {
	return {
		receipt_version: 1,
		level,
		status: 'match',
		complete: true,
		scope: {
			selection_ran: level === 'recipe',
			ranking_ran: level === 'recipe',
			layout_ran: level === 'recipe' ? 'replay' : 'none'
		},
		identity_digest: 'sha256:0123456789abcdef0123456789abcdef',
		recipe_recorded: level === 'recipe',
		checks: REPLAY_CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: REPLAY_STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: level === 'render' ? [{ kind: 'replay', code: 'scope_render_only' }] : [],
		...over
	};
}

function html(): string {
	const renderView = viewReplayReceipt(receipt('render'));
	const recipeView = viewReplayReceipt(receipt('recipe', { status: 'diverged', complete: false }));
	const comparison = compareReplayReceipts(renderView, recipeView);
	return render(ReplayCompare, {
		props: { render: renderView, recipe: recipeView, comparison }
	}).body;
}

describe('the static replay comparison', () => {
	it('renders both receipt cards with their own level wording', () => {
		const page = html();
		expect(page).toContain('Stored pages (render check)');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Recomposed pages (recipe check)');
		expect(page).toContain('Recomposed pages differed');
	});

	it('renders a semantic comparison table with a caption, scoped headers and fixed order rows', () => {
		const page = html();
		expect(page).toContain('<table');
		expect(page).toMatch(/<caption[^>]*>Stored pages compared with recomposed pages<\/caption>/);
		expect(page).toContain('scope="col"');
		expect(page).toContain('scope="row"');
		expect(page).toContain('Stored pages (render)');
		expect(page).toContain('Recomposed pages (recipe)');
		for (const name of REPLAY_CHECK_NAMES) {
			expect(page).toContain('data-compare-check="' + name + '"');
		}
		for (const name of REPLAY_STAGE_NAMES) {
			expect(page).toContain('data-compare-stage="' + name + '"');
		}
		const checkOrder = [...page.matchAll(/data-compare-check="([^"]+)"/g)].map((m) => m[1]);
		expect(checkOrder).toEqual([...REPLAY_CHECK_NAMES]);
		const stageOrder = [...page.matchAll(/data-compare-stage="([^"]+)"/g)].map((m) => m[1]);
		expect(stageOrder).toEqual([...REPLAY_STAGE_NAMES]);
		expect(page).toContain('No');
		expect(page).toContain('Yes');
	});

	it('stacks the cards on narrow screens and has no animation, storage or fetch', () => {
		const source = readFileSync(new URL('./ReplayCompare.svelte', import.meta.url), 'utf8');
		expect(source).toContain('grid-template-columns: 1fr');
		expect(source).toMatch(/@media \(min-width:/);
		expect(source).not.toMatch(/\banimation\s*:/);
		expect(source).not.toMatch(/\btransition\s*:/);
		expect(source).not.toMatch(/localStorage|sessionStorage|fetch\(|innerHTML|\{@html/);
		const page = html();
		expect(page).not.toMatch(/<script/);
	});
});
