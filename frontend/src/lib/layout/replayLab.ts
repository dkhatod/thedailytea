import {
	STAMP_ARTIFACT_WORDS,
	STAMP_REASON_WORDS,
	digestPrefix,
	reasonFor,
	type StampReason,
	type StampStatus,
	type StampStep
} from './editionStamp';

type Receipt = import('../api/generated/client').components['schemas']['EditionReplayResponse'];

export type ReplayLevel = Receipt['level'];

export interface ReplayScopeView {
	selectionRan: boolean;
	rankingRan: boolean;
	layoutRan: string;
}

export interface ReplayReceiptView {
	level: ReplayLevel;
	status: StampStatus;
	complete: boolean;
	recipeRecorded: boolean;
	identityDigestPrefix: string | null;
	scope: ReplayScopeView | null;
	checks: StampStep[];
	stages: StampStep[];
	reasons: StampReason[];
	local: boolean;
	statusWord: string;
	heading: string;
}

export interface ReplayCompareRow {
	name: string;
	render: string;
	recipe: string;
}

export interface ReplayFactRow {
	label: string;
	render: string;
	recipe: string;
}

export interface ReplayComparison {
	facts: ReplayFactRow[];
	checks: ReplayCompareRow[];
	stages: ReplayCompareRow[];
}

export const REPLAY_CHECK_NAMES = [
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

export const REPLAY_STAGE_NAMES = ['inputs', 'compose', 'fit', 'artifacts', 'verify'] as const;

export const REPLAY_HEADINGS: Record<ReplayLevel, string> = {
	render: 'Stored pages (render check)',
	recipe: 'Recomposed pages (recipe check)'
};

export const REPLAY_STATUS_WORDS: Record<ReplayLevel, Record<StampStatus, string>> = {
	render: STAMP_ARTIFACT_WORDS,
	recipe: {
		match: 'Recomposed pages matched',
		diverged: 'Recomposed pages differed',
		unavailable: 'Recomposed pages unavailable'
	}
};

const LOCAL_UNAVAILABLE_WORDS: Record<ReplayLevel, string> = {
	render: STAMP_REASON_WORDS.receipt_unavailable,
	recipe: 'Recipe check unavailable'
};

function scopeView(receipt: Receipt): ReplayScopeView | null {
	if (!receipt.scope) return null;
	return {
		selectionRan: receipt.scope.selection_ran === true,
		rankingRan: receipt.scope.ranking_ran === true,
		layoutRan: receipt.scope.layout_ran ?? 'none'
	};
}

function viewOf(receipt: Receipt): ReplayReceiptView {
	const level = receipt.level;
	return {
		level,
		status: receipt.status,
		complete: receipt.complete,
		recipeRecorded: receipt.recipe_recorded,
		identityDigestPrefix: digestPrefix(receipt.identity_digest),
		scope: scopeView(receipt),
		checks: receipt.checks.map((check) => ({ name: check.name, state: check.state })),
		stages: receipt.stages.map((stage) => ({ name: stage.name, state: stage.state })),
		reasons: receipt.reasons.map((reason) => reasonFor('replay', reason.code, reason.params)),
		local: false,
		statusWord: REPLAY_STATUS_WORDS[level][receipt.status],
		heading: REPLAY_HEADINGS[level]
	};
}

export function viewReplayReceipt(receipt: Receipt): ReplayReceiptView {
	return viewOf(receipt);
}

export function unavailableReplayReceipt(level: ReplayLevel): ReplayReceiptView {
	const reason = reasonFor('local', 'receipt_unavailable');
	reason.label = LOCAL_UNAVAILABLE_WORDS[level];
	return {
		level,
		status: 'unavailable',
		complete: false,
		recipeRecorded: false,
		identityDigestPrefix: null,
		scope: null,
		checks: [],
		stages: [],
		reasons: [reason],
		local: true,
		statusWord: REPLAY_STATUS_WORDS[level].unavailable,
		heading: REPLAY_HEADINGS[level]
	};
}

export function labHref(slug: string, number: number): string {
	return `/papers/${encodeURIComponent(slug)}/editions/${number}/replay`;
}

export function recipeRecordedWord(view: ReplayReceiptView): string {
	if (view.local) return 'Not checked';
	return view.recipeRecorded ? 'Recorded' : 'Not recorded';
}

export function scopeWords(scope: ReplayScopeView | null): string {
	if (!scope) return 'Not checked';
	const selection = scope.selectionRan ? 'Selection ran' : 'Selection not run';
	const ranking = scope.rankingRan ? 'Ranking ran' : 'Ranking not run';
	const layout =
		scope.layoutRan === 'none'
			? 'Layout not run'
			: scope.layoutRan === 'replay'
				? 'Layout replayed'
				: `Layout ${scope.layoutRan}`;
	return `${selection} · ${ranking} · ${layout}`;
}

function reasonsWord(view: ReplayReceiptView): string {
	if (view.reasons.length === 0) return 'None';
	return view.reasons
		.map((reason) => (reason.params ? `${reason.label} (${reason.params})` : reason.label))
		.join(' · ');
}

function stepState(steps: StampStep[], name: string): string {
	return steps.find((step) => step.name === name)?.state ?? 'not listed';
}

export function compareReplayReceipts(
	render: ReplayReceiptView,
	recipe: ReplayReceiptView
): ReplayComparison {
	const facts: ReplayFactRow[] = [
		{ label: 'Status', render: render.statusWord, recipe: recipe.statusWord },
		{ label: 'Complete', render: render.complete ? 'Yes' : 'No', recipe: recipe.complete ? 'Yes' : 'No' },
		{
			label: 'Identity digest',
			render: render.identityDigestPrefix ?? 'None',
			recipe: recipe.identityDigestPrefix ?? 'None'
		},
		{
			label: 'Recipe recorded',
			render: recipeRecordedWord(render),
			recipe: recipeRecordedWord(recipe)
		},
		{ label: 'Scope', render: scopeWords(render.scope), recipe: scopeWords(recipe.scope) },
		{ label: 'Reasons', render: reasonsWord(render), recipe: reasonsWord(recipe) }
	];
	const checks = REPLAY_CHECK_NAMES.map((name) => ({
		name,
		render: stepState(render.checks, name),
		recipe: stepState(recipe.checks, name)
	}));
	const stages = REPLAY_STAGE_NAMES.map((name) => ({
		name,
		render: stepState(render.stages, name),
		recipe: stepState(recipe.stages, name)
	}));
	return { facts, checks, stages };
}
