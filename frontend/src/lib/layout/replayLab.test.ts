import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';
import {
	REPLAY_CHECK_NAMES,
	REPLAY_STAGE_NAMES,
	REPLAY_STATUS_WORDS,
	compareReplayReceipts,
	labHref,
	unavailableReplayReceipt,
	viewReplayReceipt
} from './replayLab';

type Receipt = components['schemas']['EditionReplayResponse'];
type Reason = components['schemas']['ReplayReason'];
type ReasonCode = Reason['code'];

const REASON_CODES: ReasonCode[] = [
	'recipe_unrecorded',
	'recipe_invalid',
	'recipe_digest_mismatch',
	'presentation_unavailable',
	'presentation_digest_differs',
	'words_digest_differs',
	'rendition_digest_differs',
	'rendition_missing',
	'scope_editorial_only',
	'scope_render_only',
	'identity_digest_differs',
	'engine_revision_unrecorded',
	'engine_revision_differs',
	'engine_differs',
	'style_digest_differs',
	'input_version_missing',
	'facts_missing',
	'material_differs',
	'picture_facts_differs',
	'pack_digest_differs',
	'contract_digest_differs',
	'plan_differs',
	'wire_differs',
	'manifest_differs',
	'asset_missing',
	'render_verify_failed',
	'scope_unstored_preview'
];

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
		identity_digest: 'sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef',
		recipe_recorded: true,
		checks: REPLAY_CHECK_NAMES.map((name) => ({
			name,
			state: name === 'recipe' && level === 'recipe' ? 'pass' : 'skipped'
		})),
		stages: REPLAY_STAGE_NAMES.map((name) => ({
			name,
			state: level === 'recipe' && (name === 'compose' || name === 'fit') ? 'ran' : 'skipped'
		})),
		reasons: level === 'recipe' ? [] : [{ kind: 'replay', code: 'scope_render_only' }],
		...over
	};
}

describe('the replay lab view model', () => {
	it('keeps render wording on the stored pages and never claims a recipe match', () => {
		const view = viewReplayReceipt(receipt());
		expect(view.level).toBe('render');
		expect(view.heading).toBe('Stored pages (render check)');
		expect(view.statusWord).toBe('Stored pages verified');
		expect(view.statusWord.toLowerCase()).not.toContain('recipe');
		expect(REPLAY_STATUS_WORDS.render.match).toBe('Stored pages verified');
	});

	it('uses level-specific words for recipe match, divergence and unavailability', () => {
		for (const [status, word] of [
			['match', 'Recomposed pages matched'],
			['diverged', 'Recomposed pages differed'],
			['unavailable', 'Recomposed pages unavailable']
		] as const) {
			const view = viewReplayReceipt(receipt({ level: 'recipe', status }));
			expect(view.heading).toBe('Recomposed pages (recipe check)');
			expect(view.statusWord).toBe(word);
			expect(view.statusWord.toLowerCase()).not.toContain('recipe match');
			expect(view.statusWord.toLowerCase()).not.toContain('stored pages');
		}
	});

	it('shows an old NULL recipe honestly: render matches, recipe is unrecorded and unavailable', () => {
		const render = viewReplayReceipt(
			receipt({
				recipe_recorded: false,
				identity_digest: null,
				reasons: [
					{ kind: 'replay', code: 'scope_render_only' },
					{ kind: 'replay', code: 'recipe_unrecorded' }
				]
			})
		);
		expect(render.status).toBe('match');
		expect(render.recipeRecorded).toBe(false);
		expect(render.identityDigestPrefix).toBeNull();
		expect(render.reasons.map((reason) => reason.label)).toEqual([
			'Stored pages only',
			'Recipe not recorded'
		]);
		const recipe = viewReplayReceipt(
			receipt({
				level: 'recipe',
				status: 'unavailable',
				complete: false,
				recipe_recorded: false,
				reasons: [{ kind: 'replay', code: 'recipe_unrecorded' }]
			})
		);
		expect(recipe.statusWord).toBe('Recomposed pages unavailable');
		expect(recipe.reasons[0].label).toBe('Recipe not recorded');
	});

	it('maps every closed replay reason code through the one stamp reason table', () => {
		for (const code of REASON_CODES) {
			const view = viewReplayReceipt(
				receipt({
					level: 'recipe',
					reasons: [{ kind: 'replay', code } as Reason]
				})
			);
			expect(view.reasons[0].known, code).toBe(true);
			expect(view.reasons[0].label, code).not.toBe(code);
			expect(view.reasons[0].label.toLowerCase(), code).not.toContain('recipe match');
		}
	});

	it('keeps scalar reason params sorted and an unknown code raw', () => {
		const view = viewReplayReceipt(
			receipt({
				level: 'recipe',
				reasons: [
					{
						kind: 'replay',
						code: 'plan_differs',
						params: { frame: 'a4', failure: 'plan_mismatch', page: 2, nested: { a: 1 } }
					} as unknown as Reason,
					{ kind: 'replay', code: 'future_unknown' } as unknown as Reason
				]
			})
		);
		expect(view.reasons[0].params).toBe('failure plan_mismatch · frame a4 · page 2');
		expect(view.reasons[1]).toMatchObject({
			code: 'future_unknown',
			label: 'future_unknown',
			known: false
		});
	});

	it('shows what actually ran in the scope', () => {
		const render = viewReplayReceipt(receipt());
		expect(render.scope).toEqual({ selectionRan: false, rankingRan: false, layoutRan: 'none' });
		const recipe = viewReplayReceipt(receipt({ level: 'recipe' }));
		expect(recipe.scope).toEqual({ selectionRan: true, rankingRan: true, layoutRan: 'replay' });
	});

	it('builds a local unavailable view for the failed level with level-specific copy', () => {
		const render = unavailableReplayReceipt('render');
		expect(render).toMatchObject({
			level: 'render',
			status: 'unavailable',
			complete: false,
			recipeRecorded: false,
			identityDigestPrefix: null,
			local: true,
			statusWord: 'Stored pages unavailable'
		});
		expect(render.reasons[0]).toMatchObject({
			kind: 'local',
			code: 'receipt_unavailable',
			label: 'Render check unavailable',
			known: true
		});
		const recipe = unavailableReplayReceipt('recipe');
		expect(recipe).toMatchObject({
			level: 'recipe',
			status: 'unavailable',
			local: true,
			statusWord: 'Recomposed pages unavailable'
		});
		expect(recipe.reasons[0]).toMatchObject({
			kind: 'local',
			code: 'receipt_unavailable',
			label: 'Recipe check unavailable',
			known: true
		});
	});

	it('keeps the 17 checks and 5 stages in fixed contract order', () => {
		expect(REPLAY_CHECK_NAMES).toEqual([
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
		]);
		expect(REPLAY_STAGE_NAMES).toEqual(['inputs', 'compose', 'fit', 'artifacts', 'verify']);
	});

	it('compares both receipts side by side across facts, checks and stages', () => {
		const render = viewReplayReceipt(receipt());
		const recipe = viewReplayReceipt(
			receipt({
				level: 'recipe',
				status: 'diverged',
				complete: false,
				reasons: [{ kind: 'replay', code: 'plan_differs', params: { frame: 'a4' } }]
			})
		);
		const comparison = compareReplayReceipts(render, recipe);
		expect(comparison.facts.find((row) => row.label === 'Status')).toMatchObject({
			render: 'Stored pages verified',
			recipe: 'Recomposed pages differed'
		});
		expect(comparison.facts.find((row) => row.label === 'Complete')).toMatchObject({
			render: 'Yes',
			recipe: 'No'
		});
		expect(comparison.facts.find((row) => row.label === 'Reasons')?.recipe).toContain(
			'Page plan differs'
		);
		expect(comparison.checks.map((row) => row.name)).toEqual([...REPLAY_CHECK_NAMES]);
		expect(comparison.stages.map((row) => row.name)).toEqual([...REPLAY_STAGE_NAMES]);
		expect(comparison.checks.find((row) => row.name === 'recipe')).toMatchObject({
			render: 'skipped',
			recipe: 'pass'
		});
	});

	it('links only the render lab path and never a check=recipe anchor', () => {
		const href = labHref('paper-one', 12);
		expect(href).toBe('/papers/paper-one/editions/12/replay');
		expect(href).not.toContain('check=recipe');
		expect(labHref('a b', 3)).toBe('/papers/a%20b/editions/3/replay');
	});
});
