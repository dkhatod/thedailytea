/**
 * The one place the edition page gets its data (docs/auth-and-api.md §5).
 *
 * Reads the paper's edition list to find the edition by number, then its
 * detail, forwarding the session cookie on the internal network, as `api.ts`
 * does for auth. FastAPI is never reached from the browser.
 *
 * `SAMPLE_EDITIONS=1` serves the hand-written editions in `fixtures.ts` for
 * the slugs `demo`, `quiet` and `limited`. It exists for design work and the
 * Playwright suite, because the real API does not return media or bylines yet.
 */
import { error, redirect } from '@sveltejs/kit';
import type { EditionDetailDto, EditionListDto, EditionSummaryDto } from '../api/editions';
import { editionLink, neighbours, toEdition } from '../layout/adapt';
import type { EditionPageData, NextEdition } from '../layout/types';
import type { PagePlan } from '../curated/page-plan';
import type { PaperSchedule } from '../paper/schedule';
import { readerPath } from '../paper/routes';
import { FIXTURES } from './fixtures';

const SESSION_COOKIE = 'tdt_session';
const PAGE_SIZE = 100;
const MAX_PAGES = 5;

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
 * Page through the newest-first list until the number is found, and read one
 * page further when the match is the last row of its page, so the previous
 * (older) edition is known for the "back" link.
 */
async function findEdition(
	reader: Reader,
	token: string,
	profileId: string,
	number: number
): Promise<{
	match: EditionSummaryDto;
	seen: EditionSummaryDto[];
	newest: EditionSummaryDto[];
	hasMore: boolean;
} | null> {
	const seen: EditionSummaryDto[] = [];
	let newest: EditionSummaryDto[] = [];
	let firstNext: string | null = null;
	let cursor: string | null = null;

	const readPage = async (at: string | null): Promise<EditionListDto> => {
		const query = new URLSearchParams({ limit: String(PAGE_SIZE) });
		if (at) query.set('cursor', at);
		return getJson<EditionListDto>(
			reader,
			token,
			`/v1/profiles/${encodeURIComponent(profileId)}/editions?${query}`
		);
	};

	for (let page = 0; page < MAX_PAGES; page += 1) {
		const list: EditionListDto = await readPage(cursor);
		// Page one is the reader sidebar: the newest editions, in order.
		if (page === 0) {
			newest = list.items;
			firstNext = list.next_cursor;
		}
		seen.push(...list.items);
		const match = seen.find((s) => s.number === number);
		if (match) {
			// The older neighbour is the next row; it may be on the next page.
			if (seen.at(-1) === match && list.next_cursor) {
				seen.push(...(await readPage(list.next_cursor)).items);
			}
			return { match, seen, newest, hasMore: firstNext !== null };
		}
		// Newest first: once we are below the number it cannot appear later.
		const oldest = list.items.at(-1);
		if (!list.next_cursor || (oldest && oldest.number < number)) return null;
		cursor = list.next_cursor;
	}
	return null;
}

export async function loadEdition(
	reader: Reader,
	slug: string,
	number: number
): Promise<EditionPageData> {
	// A sample paper answers for itself: a number it does not have is a 404,
	// not a fall-through to an API that may not be running.
	if (process.env.SAMPLE_EDITIONS === '1' && slug in FIXTURES) {
		const sample = FIXTURES[slug];
		if (sample.number !== number) error(404, 'Edition not found');
		const earlier = number > 1 ? number - 1 : null;
		return {
			slug,
			edition: sample,
			previous: earlier ? { number: earlier, localDate: shiftDay(sample.localDate, -1) } : null,
			next: null,
			editions: [{ number: sample.number, localDate: sample.localDate }],
			hasMore: false
		};
	}

	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');

	// The URL segment is the paper's id until papers get slugs.
	const found = await findEdition(reader, token, slug, number);
	if (!found) error(404, 'Edition not found');

	const [detail, nextEdition] = await Promise.all([
		getJson<EditionDetailDto>(reader, token, `/v1/editions/${found.match.id}`),
		readNextEdition(reader, token, slug)
	]);
	const edition = toEdition(detail);
	// The plan is one page source among two, and the reader fetches it only when the engine that
	// wrote it says so: a legacy edition never pays for a request it cannot use. It stays out of
	// this payload (1.36 MB to the browser) and travels on its own compressed url (ADR-0089 §7).
	edition.planUrl = planUrlFor(found.match.id, edition.composerVersion);
	return {
		slug,
		// The id the reader records an open against (ADR-0096 §3c). The sample editions
		// above have none: no API answers for them, so there is nothing to record.
		editionId: found.match.id,
		edition,
		editions: found.newest.map((s) => editionLink(s)),
		hasMore: found.hasMore,
		nextEdition,
		...neighbours(found.seen, number)
	};
}

/**
 * Where the reader reads the curated page plan, when the curated engine composed this edition
 * (ADR-0089 §7).
 *
 * The version string is the claim: `curated/<schema>` is written only when the plan was stored
 * with the edition (`composer_record.check_binding`), so this names a url exactly when there is a
 * plan behind it. The url is the reader's own route, which asks the internal API as this reader:
 * another reader's edition is a 404 there, and a failed read leaves the reader the page source its
 * payload already gives.
 */
function planUrlFor(editionId: string, composerVersion: string | undefined): string | null {
	if (!composerVersion?.startsWith('curated/')) return null;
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
			`${baseUrl()}/v1/profiles/${encodeURIComponent(paperId)}/schedule`,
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

function shiftDay(localDate: string, days: number): string {
	const day = new Date(`${localDate}T00:00:00Z`);
	day.setUTCDate(day.getUTCDate() + days);
	return day.toISOString().slice(0, 10);
}

/**
 * The reader path for an edition id, for the legacy `/edition/{id}` URL. The
 * detail endpoint is the only read that starts from an id, not a paper number.
 */
export async function editionReaderPath(reader: Reader, editionId: string): Promise<string> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) redirect(303, '/login');

	const detail = await getJson<EditionDetailDto>(
		reader,
		token,
		`/v1/editions/${encodeURIComponent(editionId)}`
	);
	return readerPath(detail.profile_id, detail.number);
}
