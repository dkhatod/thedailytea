import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';
import {
	STAMP_ARTIFACT_WORDS,
	STAMP_REASON_WORDS,
	stampHeaderOf,
	unavailableEditionStamp,
	viewEditionStamp
} from './editionStamp';
import { PLACED } from '../server/fixtures';

type Receipt = components['schemas']['EditionReplayResponse'];
type Reason = components['schemas']['ReplayReason'];
type ReasonCode = Reason['code'];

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

describe('render receipt view model', () => {
	it('keeps the artifact fact and recipe fact separate and never claims a recipe match', () => {
		const view = viewEditionStamp(receipt({ recipe_recorded: true }));
		expect(view.status).toBe('match');
		expect(view.complete).toBe(true);
		expect(view.recipeRecorded).toBe(true);
		expect(view.local).toBe(false);
		expect(STAMP_ARTIFACT_WORDS.match).toBe('Stored pages verified');
		expect(STAMP_ARTIFACT_WORDS.match.toLowerCase()).not.toContain('recipe');
		expect(view.reasons[0]).toMatchObject({ kind: 'replay', code: 'scope_render_only', known: true });
	});

	it('shows an old edition with no recorded recipe as not recorded, even when the render receipt matches', () => {
		const view = viewEditionStamp(
			receipt({
				recipe_recorded: false,
				identity_digest: null,
				reasons: [
					{ kind: 'replay', code: 'scope_render_only' },
					{ kind: 'replay', code: 'recipe_unrecorded' }
				]
			})
		);
		expect(view.status).toBe('match');
		expect(view.recipeRecorded).toBe(false);
		expect(view.identityDigestPrefix).toBeNull();
		expect(view.reasons.map((reason) => reason.code)).toEqual([
			'scope_render_only',
			'recipe_unrecorded'
		]);
		expect(view.reasons[1].label).toBe(STAMP_REASON_WORDS.recipe_unrecorded);
		expect(view.reasons[1].label.toLowerCase()).not.toContain('match');
	});

	it('never turns a recipe-level receipt into a reader render stamp', () => {
		const view = viewEditionStamp(receipt({ level: 'recipe', status: 'match' }));
		expect(view.local).toBe(true);
		expect(view.status).toBe('unavailable');
		expect(view.recipeRecorded).toBe(false);
		expect(view.reasons[0]).toMatchObject({ kind: 'local', code: 'receipt_unavailable' });
	});

	it('keeps fixed check and stage order from the receipt', () => {
		const view = viewEditionStamp(receipt());
		expect(view.checks.map((check) => check.name)).toEqual([...CHECK_NAMES]);
		expect(view.stages.map((stage) => stage.name)).toEqual([...STAGE_NAMES]);
	});

	it('keeps only scalar reason params in a stable sorted line', () => {
		const view = viewEditionStamp(
			receipt({
				status: 'diverged',
				complete: false,
				reasons: [
					{
						kind: 'replay',
						code: 'plan_differs',
						params: {
							frame: 'a4',
							failure: 'plan_mismatch',
							page: 2,
							ok: true,
							nothing: null
						} as unknown as Reason['params']
					}
				]
			})
		);
		expect(view.reasons[0].params).toBe('failure plan_mismatch · frame a4 · nothing null · ok true · page 2');
	});

	it('drops non-scalar reason params instead of inventing prose', () => {
		const view = viewEditionStamp(
			receipt({
				reasons: [
					{
						kind: 'replay',
						code: 'plan_differs',
						params: { nested: { a: 1 }, list: [1, 2], frame: 'phone' }
					} as unknown as Reason
				]
			})
		);
		expect(view.reasons[0].params).toBe('frame phone');
	});

	it('keeps an unknown reason code as a raw code chip', () => {
		const view = viewEditionStamp(
			receipt({
				reasons: [{ kind: 'replay', code: 'future_unknown' } as unknown as Reason]
			})
		);
		expect(view.reasons[0]).toMatchObject({
			code: 'future_unknown',
			label: 'future_unknown',
			known: false
		});
	});

	it('has words for every closed replay reason code and the local unavailable code', () => {
		for (const code of REASON_CODES) {
			expect(STAMP_REASON_WORDS[code], code).toBeTruthy();
			expect(STAMP_REASON_WORDS[code].toLowerCase(), code).not.toContain('recipe match');
		}
		expect(STAMP_REASON_WORDS.receipt_unavailable).toBeTruthy();
	});

	it('uses an explicit local unavailable view when the side read fails', () => {
		const view = unavailableEditionStamp();
		expect(view).toMatchObject({
			status: 'unavailable',
			complete: false,
			recipeRecorded: false,
			identityDigestPrefix: null,
			local: true
		});
		expect(view.checks).toEqual([]);
		expect(view.stages).toEqual([]);
		expect(view.reasons).toEqual([
			{
				kind: 'local',
				code: 'receipt_unavailable',
				label: STAMP_REASON_WORDS.receipt_unavailable,
				params: null,
				known: true
			}
		]);
	});

	it('builds the stamp header from the edition detail already loaded', () => {
		const header = stampHeaderOf({ ...PLACED, composerVersion: 'curated/1' });
		expect(header).toEqual({
			paperName: PLACED.paperName,
			number: PLACED.number,
			localDate: PLACED.localDate,
			composedAt: PLACED.composedAt,
			timezone: PLACED.timezone,
			composerVersion: 'curated/1'
		});
	});
});
