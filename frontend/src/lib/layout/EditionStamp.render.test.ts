import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';
import EditionStamp from './EditionStamp.svelte';
import {
	unavailableEditionStamp,
	viewEditionStamp,
	type EditionStampHeader
} from './editionStamp';

type Receipt = components['schemas']['EditionReplayResponse'];
const CHECK_NAMES = [
	'recipe',
	'recipe_digest',
	'engine',
	'style',
	'presentation',
	'inputs',
	'sections',
	'materials',
	'picture_facts',
	'strategy',
	'proposal',
	'plan',
	'wire',
	'manifest',
	'assets',
	'inclusions',
	'shipped'
] as const;
const STAGE_NAMES = ['inputs', 'compose', 'fit', 'artifacts', 'verify'] as const;
const HEADER: EditionStampHeader = {
	paperName: 'Riverbend Daily',
	number: 42,
	localDate: '2026-10-12',
	composedAt: '2026-10-12T10:02:00Z',
	timezone: 'America/New_York',
	composerVersion: 'curated/1'
};

function receipt(over: Partial<Receipt> = {}): Receipt {
	return {
		receipt_version: 1,
		level: 'render',
		status: 'match',
		complete: true,
		scope: { selection_ran: false, ranking_ran: false, layout_ran: 'none' },
		identity_digest: 'sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef',
		recipe_recorded: true,
		checks: CHECK_NAMES.map((name) => ({ name, state: name === 'recipe' ? 'pass' : 'skipped' })),
		stages: STAGE_NAMES.map((name) => ({
			name,
			state: name === 'artifacts' || name === 'verify' ? 'pass' : 'skipped'
		})),
		reasons: [{ kind: 'replay', code: 'scope_render_only' }],
		...over
	};
}

function html(stamp = viewEditionStamp(receipt()), compact = false): string {
	return render(EditionStamp, { props: { stamp, header: HEADER, compact } }).body;
}

describe('the static edition stamp', () => {
	it('renders the final match state in server HTML with no loading state', () => {
		const page = html();
		expect(page).toContain('data-stamp-status="match"');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Render check');
		expect(page).toContain('Complete');
		expect(page).toContain('Recipe');
		expect(page).toContain('Recorded');
		expect(page).toContain('sha256:0123456789ab');
		expect(page).toContain('curated/1');
		expect(page).not.toMatch(/loading|checking\u2026/i);
	});

	it('lists all fixed checks and stages in receipt order on the full stamp', () => {
		const page = html();
		for (const name of CHECK_NAMES) expect(page).toContain('data-check-name="' + name + '"');
		for (const name of STAGE_NAMES) expect(page).toContain('data-stage-name="' + name + '"');
	});

	it('shows an old NULL recipe edition as stored pages verified and recipe not recorded', () => {
		const page = html(
			viewEditionStamp(
				receipt({
					recipe_recorded: false,
					identity_digest: null,
					reasons: [
						{ kind: 'replay', code: 'scope_render_only' },
						{ kind: 'replay', code: 'recipe_unrecorded' }
					]
				})
			)
		);
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('data-recipe-recorded="false"');
		expect(page).toContain('Not recorded');
		expect(page).toContain('data-reason-code="recipe_unrecorded"');
		expect(page.toLowerCase()).not.toContain('recipe match');
		expect(page.toLowerCase()).not.toContain('recipe verified');
	});

	it('renders an unknown reason code as its raw code chip and a known code with its word', () => {
		const page = html(
			viewEditionStamp(
				receipt({
					status: 'diverged',
					complete: false,
					reasons: [
						{ kind: 'replay', code: 'plan_differs', params: { frame: 'a4' } },
						{ kind: 'replay', code: 'future_unknown' } as unknown as components['schemas']['ReplayReason']
					]
				})
			)
		);
		expect(page).toContain('Stored pages differ');
		expect(page).toContain('Incomplete');
		expect(page).toContain('frame a4');
		expect(page).toContain('future_unknown');
	});

	it('renders the explicit local unavailable fallback without claiming a recipe fact', () => {
		const page = html(unavailableEditionStamp());
		expect(page).toContain('data-stamp-status="unavailable"');
		expect(page).toContain('Stored pages unavailable');
		expect(page).toContain('data-reason-code="receipt_unavailable"');
		expect(page).toContain('Render check unavailable');
		expect(page).toContain('data-recipe-recorded="unknown"');
		expect(page).toContain('Not checked');
		expect(page).not.toContain('Not recorded');
	});

	it('keeps a compact stamp for print and reader chrome with the artifact and recipe facts', () => {
		const page = html(viewEditionStamp(receipt()), true);
		expect(page).toContain('data-stamp-compact="true"');
		expect(page).toContain('aria-label="Edition check"');
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Recipe');
		expect(page).not.toContain('data-check-name');
		expect(page).not.toContain('<h2');
	});
});

describe('the stamp motion, print and storage boundaries', () => {
	const source = readFileSync(new URL('./EditionStamp.svelte', import.meta.url), 'utf8');
	const model = readFileSync(new URL('./editionStamp.ts', import.meta.url), 'utf8');

	it('has no animation or transition, so reduced motion and print show the final state at 0s', () => {
		expect(source).not.toMatch(/\banimation\s*:/);
		expect(source).not.toMatch(/\btransition\s*:/);
		const css = source.slice(source.indexOf('<style>'));
		const print = css.slice(css.indexOf('@media print'));
		expect(print).toContain('.edition-stamp');
		expect(print).not.toMatch(/\.edition-stamp[^{}]*\{[^}]*display\s*:\s*none/);
		expect(print).toContain('.stamp-details');
	});

	it('uses no browser storage and no browser fetch in the stamp view', () => {
		expect(source).not.toMatch(/localStorage|sessionStorage|fetch\(/);
		expect(model).not.toMatch(/localStorage|sessionStorage|fetch\(/);
	});
});
