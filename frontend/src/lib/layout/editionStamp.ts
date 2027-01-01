import type { components } from '../api/generated/client';
import type { Edition } from './types';

type Receipt = components['schemas']['EditionReplayResponse'];
type WireReason = components['schemas']['ReplayReason'];
type WireReasonCode = WireReason['code'];

export type StampReasonCode = WireReasonCode | 'receipt_unavailable';
export type StampStatus = Receipt['status'];

export interface StampReason {
	kind: 'replay' | 'local';
	code: string;
	label: string;
	params: string | null;
	known: boolean;
}

export interface StampStep {
	name: string;
	state: string;
}

export interface EditionStampView {
	status: StampStatus;
	complete: boolean;
	recipeRecorded: boolean;
	identityDigestPrefix: string | null;
	checks: StampStep[];
	stages: StampStep[];
	reasons: StampReason[];
	local: boolean;
}

export interface EditionStampHeader {
	paperName: string;
	number: number;
	localDate: string;
	composedAt: string;
	timezone: string;
	composerVersion?: string;
}

export const STAMP_ARTIFACT_WORDS: Record<StampStatus, string> = {
	match: 'Stored pages verified',
	diverged: 'Stored pages differ',
	unavailable: 'Stored pages unavailable'
};

export const STAMP_REASON_WORDS: Record<StampReasonCode, string> = {
	recipe_unrecorded: 'Recipe not recorded',
	recipe_invalid: 'Recipe unreadable',
	recipe_digest_mismatch: 'Recipe digest differs',
	presentation_unavailable: 'Presentation not recorded',
	presentation_digest_differs: 'Presentation differs',
	words_digest_differs: 'Words differ',
	rendition_digest_differs: 'Picture rendition differs',
	rendition_missing: 'Picture rendition missing',
	scope_editorial_only: 'Editorial editions only',
	scope_render_only: 'Stored pages only',
	identity_digest_differs: 'Composition identity differs',
	engine_revision_unrecorded: 'Engine revision not recorded',
	engine_revision_differs: 'Engine revision differs',
	engine_differs: 'Engine differs',
	style_digest_differs: 'Style differs',
	input_version_missing: 'Stored item version missing',
	facts_missing: 'Facts missing',
	material_differs: 'Source material differs',
	picture_facts_differs: 'Picture facts differ',
	pack_digest_differs: 'Style pack differs',
	contract_digest_differs: 'Contract differs',
	plan_differs: 'Page plan differs',
	wire_differs: 'Reader wire differs',
	manifest_differs: 'Artifact manifest differs',
	asset_missing: 'Asset missing',
	render_verify_failed: 'Page verification failed',
	scope_unstored_preview: 'Preview only',
	receipt_unavailable: 'Render check unavailable'
};

function isScalar(value: unknown): value is string | number | boolean | null {
	return value === null || typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean';
}

function reasonParams(params: Record<string, unknown> | undefined): string | null {
	if (!params) return null;
	const entries = Object.entries(params).filter(([, value]) => isScalar(value));
	if (entries.length === 0) return null;
	entries.sort(([a], [b]) => a.localeCompare(b));
	return entries.map(([key, value]) => `${key} ${String(value)}`).join(' · ');
}

export function reasonFor(kind: StampReason['kind'], code: string, params?: Record<string, unknown>): StampReason {
	const known = Object.prototype.hasOwnProperty.call(STAMP_REASON_WORDS, code);
	return {
		kind,
		code,
		label: known ? STAMP_REASON_WORDS[code as StampReasonCode] : code,
		params: reasonParams(params),
		known
	};
}

export function digestPrefix(digest: string | null | undefined): string | null {
	if (!digest) return null;
	return digest.slice(0, 19);
}

export function unavailableEditionStamp(): EditionStampView {
	return {
		status: 'unavailable',
		complete: false,
		recipeRecorded: false,
		identityDigestPrefix: null,
		checks: [],
		stages: [],
		reasons: [reasonFor('local', 'receipt_unavailable')],
		local: true
	};
}

export function viewEditionStamp(receipt: Receipt): EditionStampView {
	if (receipt.level !== 'render') return unavailableEditionStamp();
	return {
		status: receipt.status,
		complete: receipt.complete,
		recipeRecorded: receipt.recipe_recorded,
		identityDigestPrefix: digestPrefix(receipt.identity_digest),
		checks: receipt.checks.map((check) => ({ name: check.name, state: check.state })),
		stages: receipt.stages.map((stage) => ({ name: stage.name, state: stage.state })),
		reasons: receipt.reasons.map((reason) => reasonFor('replay', reason.code, reason.params)),
		local: false
	};
}

export function stampHeaderOf(edition: Edition): EditionStampHeader {
	return {
		paperName: edition.paperName,
		number: edition.number,
		localDate: edition.localDate,
		composedAt: edition.composedAt,
		timezone: edition.timezone,
		composerVersion: edition.composerVersion
	};
}
