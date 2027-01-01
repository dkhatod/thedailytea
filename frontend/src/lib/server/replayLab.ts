import { redirect } from '@sveltejs/kit';
import { parseReplayReceipt } from './editionStamp';
import {
	unavailableReplayReceipt,
	viewReplayReceipt,
	type ReplayLevel,
	type ReplayReceiptView
} from '../layout/replayLab';

const SESSION_COOKIE = 'tdt_session';

export interface ReplayLabReader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
}

function baseUrl(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

export async function loadReplayReceipt(
	reader: ReplayLabReader,
	editionId: string,
	level: ReplayLevel
): Promise<ReplayReceiptView> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');
	let response: Response;
	try {
		response = await reader.fetch(
			`${baseUrl()}/v1/editions/${encodeURIComponent(editionId)}/replay?level=${level}`,
			{ headers: { cookie: `${SESSION_COOKIE}=${token}` } }
		);
	} catch {
		return unavailableReplayReceipt(level);
	}
	if (response.status === 401) redirect(303, '/login');
	if (!response.ok) return unavailableReplayReceipt(level);
	let payload: unknown;
	try {
		payload = await response.json();
	} catch {
		return unavailableReplayReceipt(level);
	}
	const receipt = parseReplayReceipt(payload, editionId, level);
	return receipt ? viewReplayReceipt(receipt) : unavailableReplayReceipt(level);
}
