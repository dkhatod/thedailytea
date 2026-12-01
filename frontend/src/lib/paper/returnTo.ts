/**
 * Where a form action sends the browser back to, when the page that posted it
 * is not the Sources page (setup, issue 109). The value comes from a hidden
 * form field, so it is checked: only a path on this site is accepted, never
 * `//host`, a backslash form, a scheme or a control character. Anything else
 * falls back to the caller's default, so `/sources` behaves exactly as before.
 */

/** The path, if it is safe to redirect to; otherwise null. */
export function safeReturnPath(raw: unknown): string | null {
	if (typeof raw !== 'string') return null;
	if (!raw.startsWith('/') || raw.startsWith('//')) return null;
	if (raw.includes('\\') || /[\u0000-\u001f\u007f]/.test(raw)) return null;
	if (raw.length > 512) return null;
	return raw;
}

/** `path` with these query parameters set (replacing any of the same name). */
export function withQuery(path: string, params: Record<string, string>): string {
	const url = new URL(path, 'http://site.invalid');
	for (const [key, value] of Object.entries(params)) url.searchParams.set(key, value);
	return `${url.pathname}${url.search}${url.hash}`;
}
