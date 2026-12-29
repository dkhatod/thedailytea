/**
 * The one place the edition page gets its data (docs/auth-and-api.md §5).
 *
 * Resolves the edition by its paper number in one call
 * (`GET /v1/papers/{id}/editions/by-number/{number}`, read-path-1), then its
 * detail, forwarding the session cookie on the internal network, as `api.ts`
 * does for auth. FastAPI is never reached from the browser.
 */
import { error, redirect } from '@sveltejs/kit';
import type { components } from '../api/generated/client';
import { editionLink, toEdition } from '../layout/adapt';
import { readCreditConfig } from './creditConfig';
import { loadEditionStamp } from './editionStamp';
import type { EditionPageData, NextEdition } from '../layout/types';
import type { ReaderPagePlan } from '../curated/page-plan';
import type { PaperSchedule } from '../paper/schedule';

const SESSION_COOKIE = 'tdt_session';
/** How many recent editions the reader sidebar asks for. */
const SIDEBAR_LIMIT = 100;

type EditionLookupDto = components['schemas']['EditionLookupResponse'];
type EditionDetailResponse = components['schemas']['EditionDetailResponse'];

interface Reader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
}

function baseUrl(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

async function getJson<T>(reader: Reader, token: string, path: string): Promise<T> {
	let response: Response;
	try {
		response = await reader.fetch(`${baseUrl()}${path}`, {
			headers: { cookie: `${SESSION_COOKIE}=${token}` }
		});
	} catch {
		error(503, 'The server could not be reached. Try again soon.');
	}
	if (response.status === 401) redirect(303, '/login');
	if (response.status === 404) error(404, 'Edition not found');
	if (!response.ok) error(502, 'The edition could not be loaded.');
	return (await response.json()) as T;
}

/**
 * The edition by number, its nearest older/newer neighbours, and the reader
 * sidebar page — one API call, no list scan (read-path-1).
 */
export async function lookupEdition(
	reader: Reader,
	token: string,
	profileId: string,
	number: number
): Promise<EditionLookupDto> {
	return getJson<EditionLookupDto>(
		reader,
		token,
		`/v1/papers/${encodeURIComponent(profileId)}/editions/by-number/${number}?limit=${SIDEBAR_LIMIT}`
	);
}

export async function loadPrintPlan(
	reader: Reader,
	editionId: string
): Promise<ReaderPagePlan | null> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');
	let response: Response;
	try {
		response = await reader.fetch(
			`${baseUrl()}/v1/editions/${encodeURIComponent(editionId)}/plan/wire?frame=a4&encoding=identity`,
			{
				headers: {
					cookie: `${SESSION_COOKIE}=${token}`,
					'accept-encoding': 'identity'
				}
			}
		);
	} catch {
		error(502, 'The print edition could not be loaded.');
	}
	if (response.status === 401) redirect(303, '/login');
	if (response.status === 404) return null;
	if (!response.ok) error(502, 'The print edition could not be loaded.');
	let plan: unknown;
	try {
		plan = await response.json();
	} catch {
		error(502, 'The print edition could not be loaded.');
	}
	const candidate = plan as Partial<ReaderPagePlan> | null;
	if (
		!candidate ||
		typeof candidate !== 'object' ||
		candidate.frame_id !== 'a4' ||
		candidate.edition_id !== editionId ||
		!Array.isArray(candidate.pages) ||
		candidate.pages.length === 0
	) {
		error(502, 'The print edition could not be loaded.');
	}
	return candidate as ReaderPagePlan;
}

export async function loadEdition(
	reader: Reader,
	slug: string,
	number: number
): Promise<EditionPageData> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');

	// The URL segment is the paper's id until papers get slugs.
	const found = await lookupEdition(reader, token, slug, number);
	const editionId = found.edition.id;

	const [detail, nextEdition, editionStamp] = await Promise.all([
		getJson<EditionDetailResponse>(reader, token, `/v1/editions/${editionId}`),
		readNextEdition(reader, token, slug),
		loadEditionStamp(reader, editionId)
	]);
	const credit = readCreditConfig();
	const edition = toEdition(detail, {
		creditDisplay: credit.display,
		creditPlacement: credit.placement
	});
	edition.planUrl = planUrlFor(editionId);
	return {
		slug,
		// The id the reader records an open against (ADR-0096 §3c).
		editionId,
		edition,
		editionStamp,
		editions: found.recent.map((s) => editionLink(s)),
		hasMore: found.has_more,
		nextEdition,
		previous: found.previous ? editionLink(found.previous) : null,
		next: found.next ? editionLink(found.next) : null
	};
}

function planUrlFor(editionId: string): string {
	return `/api/editions/${encodeURIComponent(editionId)}/plan/a4`;
}

/**
 * The paper's next scheduled edition. A side line, not the page: any failure
 * leaves it out instead of failing the edition.
 */
async function readNextEdition(
	reader: Reader,
	token: string,
	paperId: string
): Promise<NextEdition | null> {
	try {
		const response = await reader.fetch(
			`${baseUrl()}/v1/papers/${encodeURIComponent(paperId)}/schedule`,
			{ headers: { cookie: `${SESSION_COOKIE}=${token}` } }
		);
		if (!response.ok) return null;
		const schedule = (await response.json()) as PaperSchedule;
		return schedule.next_compose_at
			? { at: schedule.next_compose_at, timezone: schedule.timezone }
			: null;
	} catch {
		return null;
	}
}
