/**
 * The reader's saved settings, server side (ADR-0014).
 *
 * The browser never talks to FastAPI: these calls forward the session cookie to
 * the internal API, like the edition reads. A failure to read settings must
 * never cost a reader their paper, so `loadReaderPrefs` answers null and the
 * reader falls back on its device defaults.
 */
import type { ReaderPrefsPayload } from '../reader/settings';

/** The part of a SvelteKit loader context these calls need. */
type ReaderContext = {
	fetch: typeof fetch;
	cookies: { get(name: string): string | undefined };
};

const SESSION_COOKIE = 'tdt_session';

function apiBase(): string {
	return process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
}

function authHeaders(token: string): Record<string, string> {
	return { cookie: `${SESSION_COOKIE}=${token}`, 'content-type': 'application/json' };
}

export async function loadReaderPrefs(reader: ReaderContext): Promise<ReaderPrefsPayload | null> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) return null;
	try {
		const response = await reader.fetch(`${apiBase()}/v1/reader/prefs`, {
			headers: authHeaders(token)
		});
		if (!response.ok) return null;
		return (await response.json()) as ReaderPrefsPayload;
	} catch {
		// A settings read is never worth a 500 on the reader's paper.
		return null;
	}
}

export async function saveReaderPrefs(
	reader: ReaderContext,
	payload: ReaderPrefsPayload
): Promise<boolean> {
	const token = reader.cookies.get(SESSION_COOKIE);
	if (!token) return false;
	const response = await reader.fetch(`${apiBase()}/v1/reader/prefs`, {
		method: 'PUT',
		headers: authHeaders(token),
		body: JSON.stringify(payload)
	});
	return response.ok;
}
