import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../../../../../../lib/api/generated/client';
import {
	REPLAY_CHECK_NAMES,
	REPLAY_STAGE_NAMES,
	unavailableReplayReceipt,
	viewReplayReceipt,
	type ReplayReceiptView
} from '../../../../../../lib/layout/replayLab';
import Page from './+page.svelte';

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
		reasons:
			level === 'render'
				? [{ kind: 'replay', code: 'scope_render_only' }]
				: [{ kind: 'replay', code: 'engine_revision_unrecorded' }],
		...over
	};
}

const EDITION = {
	id: '10000000-0000-4000-8000-000000000003',
	number: 3,
	localDate: '2026-10-12',
	composedAt: '2026-10-12T10:00:00Z'
};

function html(options: {
	recipeChecked?: boolean;
	renderReceipt?: ReplayReceiptView;
	recipeReceipt?: ReplayReceiptView | null;
} = {}): string {
	const data = {
		slug: 'paper',
		edition: EDITION,
		renderReceipt: options.renderReceipt ?? viewReplayReceipt(receipt('render')),
		recipeChecked: options.recipeChecked ?? false,
		recipeReceipt:
			options.recipeReceipt === undefined
				? options.recipeChecked
					? viewReplayReceipt(receipt('recipe'))
					: null
				: options.recipeReceipt
	};
	return render(Page, {
		props: { data, params: { slug: 'paper', number: '3' }, form: null }
	}).body;
}

describe('the static replay lab page', () => {
	it('shows the stored pages receipt by default with an explicit native GET recipe form', () => {
		const page = html();
		expect([...page.matchAll(/<h1[\s>]/g)]).toHaveLength(1);
		expect(page).toMatch(/<h1[^>]*>[\s\S]*?Replay lab[\s\S]*?<\/h1>/);
		expect(page).toContain('No. 3');
		expect(page).toContain('2026-10-12');
		expect(page).toContain('Stored pages (render check)');
		expect(page).toContain('Stored pages verified');
		expect(page).not.toContain('Recomposed pages (recipe check)');
		expect(page).not.toContain('compare-table');
		expect(page).toMatch(/<form[^>]*method="get"/);
		expect(page).toMatch(/<input[^>]*type="hidden"[^>]*name="check"[^>]*value="recipe"/);
		expect(page).toMatch(/<button[^>]*type="submit"[^>]*>Run recomposition<\/button>/);
		expect(page).toContain('href="/papers/paper/editions/3"');
		expect(page).toContain('Replay lab');
		expect(page).not.toMatch(/href="[^"]*check=recipe/);
		expect(page).not.toMatch(/<script|onsubmit|onclick/);
	});

	it('shows both receipts side by side after check=recipe with a full comparison table', () => {
		const page = html({ recipeChecked: true });
		expect(page).toContain('Stored pages (render check)');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Recomposed pages (recipe check)');
		expect(page).toContain('Recomposed pages matched');
		expect(page).toContain('Engine revision not recorded');
		expect(page).toMatch(/<caption[^>]*>Stored pages compared with recomposed pages<\/caption>/);
		for (const name of REPLAY_CHECK_NAMES) expect(page).toContain('data-compare-check="' + name + '"');
		for (const name of REPLAY_STAGE_NAMES) expect(page).toContain('data-compare-stage="' + name + '"');
		expect(page).not.toMatch(/href="[^"]*check=recipe/);
		expect(page).toMatch(/<form[^>]*method="get"/);
	});

	it('keeps the stored card when the recipe side read fails locally', () => {
		const page = html({
			recipeChecked: true,
			recipeReceipt: unavailableReplayReceipt('recipe')
		});
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Recomposed pages unavailable');
		expect(page).toContain('Recipe check unavailable');
		expect(page).toContain('data-reason-code="receipt_unavailable"');
		expect(page.toLowerCase()).not.toContain('recipe match');
	});

	it('states the honest limits in the lab copy', () => {
		const page = html();
		expect(page).toContain('editorial');
		expect(page).toContain('frozen recipe');
		expect(page).toContain('stored picture rows');
		expect(page).not.toContain('reuses stored rendition attachments');
	});
});

describe('the replay lab page boundaries', () => {
	const pageSource = readFileSync(new URL('./+page.svelte', import.meta.url), 'utf8');
	const modelSource = readFileSync(
		new URL('../../../../../../lib/layout/replayLab.ts', import.meta.url),
		'utf8'
	);
	const serverSource = readFileSync(
		new URL('../../../../../../lib/server/replayLab.ts', import.meta.url),
		'utf8'
	);

	it('works without JavaScript, with native form/details, semantic headings and table', () => {
		const page = html({ recipeChecked: true });
		expect(page).toContain('<details');
		expect(page).toMatch(/<summary[^>]*>/);
		expect(page).toContain('<table');
		expect(page).not.toMatch(/<script/);
		const levels = [...page.matchAll(/<h([1-6])[\s>]/g)].map((m) => Number(m[1]));
		expect(levels[0]).toBe(1);
		for (let i = 1; i < levels.length; i += 1) {
			expect(levels[i]).toBeLessThanOrEqual(levels[i - 1] + 1);
		}
	});

	it('has no animation or transition under reduced motion, hides the run control in print and keeps facts', () => {
		for (const source of [pageSource]) {
			expect(source).not.toMatch(/\banimation\s*:/);
			expect(source).not.toMatch(/\btransition\s*:/);
		}
		const print = pageSource.slice(pageSource.indexOf('@media print'));
		expect(print).toContain('.run-form');
		expect(print).toContain('.back-link');
		expect(print).toMatch(/\.run-form[^{}]*\{[^}]*display\s*:\s*none/);
		expect(print).toMatch(/\.back-link[^{}]*\{[^}]*display\s*:\s*none/);
		expect(print).not.toMatch(/\.replay-card[^{}]*\{[^}]*display\s*:\s*none/);
	});

	it('uses visible keyboard focus and existing ink/accent tokens for contrast', () => {
		expect(pageSource).toContain(':focus-visible');
		expect(pageSource).toContain('var(--ink)');
		expect(pageSource).toContain('var(--accent)');
		const cardSource = readFileSync(
			new URL('../../../../../../lib/layout/ReplayReceiptCard.svelte', import.meta.url),
			'utf8'
		);
		expect(cardSource).toContain(':focus-visible');
		expect(cardSource).toContain('var(--ink)');
	});

	it('uses no browser fetch, storage, raw HTML or innerHTML and never mints a receipt ETag', () => {
		for (const source of [pageSource, modelSource]) {
			expect(source).not.toMatch(/localStorage|sessionStorage|fetch\(|innerHTML|\{@html/);
		}
		expect(serverSource).not.toMatch(/etag|cache-control/i);
		expect(serverSource).not.toMatch(/localStorage|sessionStorage|innerHTML|\{@html/);
	});

	it('keeps the recipe level out of every anchor so hover preload cannot run it', () => {
		expect(pageSource).not.toMatch(/href="[^"]*check=recipe/);
		expect(modelSource).not.toMatch(/check=recipe/);
		expect(serverSource).not.toMatch(/check=recipe/);
		expect(html({ recipeChecked: true })).not.toMatch(/href="[^"]*check=recipe/);
	});
});
