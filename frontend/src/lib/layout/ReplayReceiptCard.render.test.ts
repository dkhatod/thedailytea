import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';
import ReplayReceiptCard from './ReplayReceiptCard.svelte';
import {
	REPLAY_CHECK_NAMES,
	REPLAY_STAGE_NAMES,
	unavailableReplayReceipt,
	viewReplayReceipt
} from './replayLab';

type Receipt = components['schemas']['EditionReplayResponse'];

function receipt(over: Partial<Receipt> = {}): Receipt {
	const level = over.level ?? 'render';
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
		recipe_recorded: true,
		checks: REPLAY_CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: REPLAY_STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: level === 'recipe' ? [] : [{ kind: 'replay', code: 'scope_render_only' }],
		...over
	};
}

function html(view = viewReplayReceipt(receipt())): string {
	return render(ReplayReceiptCard, { props: { receipt: view } }).body;
}

describe('the static replay receipt card', () => {
	it('renders the stored pages card with level-specific facts, scope and reasons', () => {
		const page = html();
		expect(page).toContain('data-replay-level="render"');
		expect(page).toContain('data-receipt-status="match"');
		expect(page).toContain('Stored pages (render check)');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Selection not run');
		expect(page).toContain('Ranking not run');
		expect(page).toContain('Layout not run');
		expect(page).toContain('data-reason-code="scope_render_only"');
		expect(page).toContain('Stored pages only');
		expect(page).toContain('sha256:0123456789ab');
		expect(page.toLowerCase()).not.toContain('recomposed');
	});

	it('renders the recomposed card with recipe words, scope and details', () => {
		const page = html(viewReplayReceipt(receipt({ level: 'recipe' })));
		expect(page).toContain('data-replay-level="recipe"');
		expect(page).toContain('Recomposed pages (recipe check)');
		expect(page).toContain('Recomposed pages matched');
		expect(page).toContain('Selection ran');
		expect(page).toContain('Ranking ran');
		expect(page).toContain('Layout replayed');
		expect(page).toContain('<details');
		expect(page).toMatch(/<summary[^>]*>Checks and stages<\/summary>/);
		for (const name of REPLAY_CHECK_NAMES) expect(page).toContain('data-check-name="' + name + '"');
		for (const name of REPLAY_STAGE_NAMES) expect(page).toContain('data-stage-name="' + name + '"');
		expect(page.toLowerCase()).not.toContain('recipe match');
		expect(page.toLowerCase()).not.toContain('stored pages verified');
	});

	it('shows an old NULL recipe as not recorded and a failed side read as not checked', () => {
		const old = html(
			viewReplayReceipt(
				receipt({
					recipe_recorded: false,
					identity_digest: null,
					reasons: [{ kind: 'replay', code: 'recipe_unrecorded' }]
				})
			)
		);
		expect(old).toContain('data-recipe-recorded="false"');
		expect(old).toContain('Not recorded');
		expect(old).toContain('Recipe not recorded');
		const local = html(unavailableReplayReceipt('recipe'));
		expect(local).toContain('data-recipe-recorded="unknown"');
		expect(local).toContain('Not checked');
		expect(local).toContain('Recomposed pages unavailable');
		expect(local).toContain('Recipe check unavailable');
		expect(local).toContain('data-reason-code="receipt_unavailable"');
	});

	it('renders scalar reason params and an unknown code raw without markup', () => {
		const page = html(
			viewReplayReceipt(
				receipt({
					level: 'recipe',
					status: 'diverged',
					complete: false,
					reasons: [
						{ kind: 'replay', code: 'plan_differs', params: { frame: 'a4', page: 2 } },
						{ kind: 'replay', code: '<b>future_unknown</b>' } as unknown as components['schemas']['ReplayReason']
					]
				})
			)
		);
		expect(page).toContain('Recomposed pages differed');
		expect(page).toContain('Incomplete');
		expect(page).toContain('Page plan differs');
		expect(page).toContain('frame a4 · page 2');
		expect(page).toContain('&lt;b>future_unknown&lt;/b>');
		expect(page).not.toContain('<b>future_unknown</b>');
	});
});

describe('the replay receipt card boundaries', () => {
	const source = readFileSync(new URL('./ReplayReceiptCard.svelte', import.meta.url), 'utf8');

	it('has no animation or transition and keeps facts in print while hiding details', () => {
		expect(source).not.toMatch(/\banimation\s*:/);
		expect(source).not.toMatch(/\btransition\s*:/);
		const print = source.slice(source.indexOf('@media print'));
		expect(print).toContain('.receipt-details');
		expect(print).toMatch(/\.receipt-details[^{}]*\{[^}]*display\s*:\s*none/);
		expect(print).not.toMatch(/\.replay-card[^{}]*\{[^}]*display\s*:\s*none/);
	});

	it('uses no browser fetch, storage or raw HTML', () => {
		expect(source).not.toMatch(/localStorage|sessionStorage|fetch\(|innerHTML|\{@html/);
	});
});
