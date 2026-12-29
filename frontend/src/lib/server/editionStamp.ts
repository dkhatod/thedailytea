import { redirect } from '@sveltejs/kit';
import type { components } from '../api/generated/client';
import {
	unavailableEditionStamp,
	viewEditionStamp,
	type EditionStampView
} from '../layout/editionStamp';

type Receipt = components['schemas']['EditionReplayResponse'];
const SESSION_COOKIE = 'tdt_session';
const RECEIPT_STATUSES = new Set(['match', 'diverged', 'unavailable']);
const CHECK_STATES = new Set(['pass', 'fail', 'skipped']);
const STAGE_STATES = new Set(['pass', 'fail', 'skipped', 'ran']);

export interface StampReader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
}

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isScalar(value: unknown): boolean {
	return value === null || typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean';
}

function isReason(value: unknown): boolean {
	if (!isRecord(value)) return false;
	if (value.kind !== 'replay' || typeof value.code !== 'string') return false;
	if (value.params === undefined) return true;
	return isRecord(value.params) && Object.values(value.params).every(isScalar);
}

function isStep(value: unknown, states: Set<string>): boolean {
	return (
		isRecord(value) &&
		typeof value.name === 'string' &&
		typeof value.state === 'string' &&
		states.has(value.state)
	);
}

export function parseReplayReceipt(
	payload: unknown,
	editionId: string,
	level: Receipt['level']
): Receipt | null {
	if (!isRecord(payload)) return null;
	if ('edition_id' in payload && payload.edition_id !== editionId) return null;
	if (payload.receipt_version !== 1 || payload.level !== level) return null;
	if (typeof payload.status !== 'string' || !RECEIPT_STATUSES.has(payload.status)) return null;
	if (typeof payload.complete !== 'boolean' || typeof payload.recipe_recorded !== 'boolean') return null;
	if (payload.identity_digest !== undefined && payload.identity_digest !== null && typeof payload.identity_digest !== 'string') {
		return null;
	}
	if (payload.scope !== undefined && !isRecord(payload.scope)) return null;
	if (!Array.isArray(payload.checks) || !payload.checks.every((check) => isStep(check, CHECK_STATES))) return null;
	if (!Array.isArray(payload.stages) || !payload.stages.every((stage) => isStep(stage, STAGE_STATES))) return null;
	if (!Array.isArray(payload.reasons) || !payload.reasons.every(isReason)) return null;
	return payload as unknown as Receipt;
}

export function parseRenderReceipt(payload: unknown, editionId: string): Receipt | null {
	return parseReplayReceipt(payload, editionId, 'render');
}

function baseUrl(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

export async function loadEditionStamp(
	reader: StampReader,
	editionId: string
): Promise<EditionStampView> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');
	let response: Response;
	try {
		response = await reader.fetch(
			`${baseUrl()}/v1/editions/${encodeURIComponent(editionId)}/replay?level=render`,
			{ headers: { cookie: `${SESSION_COOKIE}=${token}` } }
		);
	} catch {
		return unavailableEditionStamp();
	}
	if (response.status === 401) redirect(303, '/login');
	if (!response.ok) return unavailableEditionStamp();
	let payload: unknown;
	try {
		payload = await response.json();
	} catch {
		return unavailableEditionStamp();
	}
	const receipt = parseRenderReceipt(payload, editionId);
	return receipt ? viewEditionStamp(receipt) : unavailableEditionStamp();
}
