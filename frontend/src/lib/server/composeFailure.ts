import type { ComposeFailureReason } from '../paper/composeErrors';

/**
 * Why this paper's newest compose did not print (ADR-0089 §2, step 5 exit proof).
 *
 * A curated failure leaves the paper with an older edition and a failed job, so the reason
 * lives on the job, not on the edition: the list names the newest unresolved one, and the
 * status carries `{kind, code, params}`. A legacy paper fails the same way, so this read is
 * not curated-only — it is the reader's answer to "where is today's paper?".
 *
 * Nothing here blocks the page: a failed read is `null`, and the edition opens without it.
 */
export interface ComposeFailure {
	/** The code the job recorded (`curated-failed`, `edition_page_limit`, …). */
	error: string | null;
	reason: ComposeFailureReason | null;
}

interface Reader {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
}

/** The typed `Job.error` the API returns: code, category, retryable, optional reason. */
interface JobError {
	code: string;
	category: string;
	retryable: boolean;
	reason?: ComposeFailureReason | null;
}

interface FailedJob {
	id: number;
	error: JobError | null;
}

interface JobStatus {
	status: string;
	error: JobError | null;
}

const SESSION_COOKIE = 'tdt_session';

function baseUrl(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

async function getJson<T>(reader: Reader, path: string): Promise<T | null> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) return null;
	try {
		const response = await reader.fetch(`${baseUrl()}${path}`, {
			headers: { cookie: `${SESSION_COOKIE}=${token}` }
		});
		if (!response.ok) return null;
		return (await response.json()) as T;
	} catch {
		return null;
	}
}

export async function loadComposeFailure(
	reader: Reader,
	paperId: string
): Promise<ComposeFailure | null> {
	const list = await getJson<{ items: FailedJob[] }>(
		reader,
		`/v1/jobs/failures?profile_id=${paperId}&unresolved=true&limit=1`
	);
	const job = list?.items?.[0];
	if (!job) return null;
	// The list names the job and its code; the reason is on the status, which is also what a
	// retry surface polls. One extra read, and only when a compose failed.
	const status = await getJson<JobStatus>(reader, `/v1/jobs/${job.id}`);
	const error = job.error ?? status?.error ?? null;
	return { error: error?.code ?? null, reason: error?.reason ?? null };
}
