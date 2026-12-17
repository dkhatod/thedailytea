/**
 * HTTP validators and cache policy for the read path (read-path-1, scout study §7.2c).
 *
 * One place owns the ETag comparison, the gzip acceptance test and the two cache-control
 * policies, so `hooks.server.ts` (SSR HTML) and the plan route cannot drift apart.
 */
import { createHash } from 'node:crypto';

/** The edition HTML is per-reader (`private`) and revalidates after five minutes. */
export const EDITION_HTML_CACHE_CONTROL = 'private, max-age=300, stale-while-revalidate=86400';

/** A composed frame is immutable and per-reader; the browser keeps it for a year. */
export const PLAN_CACHE_CONTROL = 'private, max-age=31536000, immutable';

/** A strong ETag over the exact bytes sent. */
export function etagFor(bytes: Uint8Array | string): string {
	return `"${createHash('sha256').update(bytes).digest('base64url')}"`;
}

/**
 * A weak ETag over a body that may be sent gzip or identity: one tag shared by both codings.
 *
 * A strong validator must name the exact bytes sent (RFC 9110 §8.8.3.3), so the plan route
 * hashes its JSON weakly rather than claiming one strong tag for two different byte streams.
 */
export function weakEtagFor(bytes: Uint8Array | string): string {
	return `W/${etagFor(bytes)}`;
}

/** Weak comparison over an If-None-Match list (RFC 9110 §13.1.2): both sides drop `W/`. */
export function ifNoneMatchMatches(header: string | null, etag: string): boolean {
	if (!header) return false;
	const base = etag.replace(/^W\//, '');
	for (const raw of header.split(',')) {
		const candidate = raw.trim();
		if (candidate === '*') return true;
		if (candidate.replace(/^W\//, '') === base) return true;
	}
	return false;
}

/** Whether the client accepts gzip (honours `gzip;q=0`). */
export function acceptsGzip(header: string | null): boolean {
	if (!header) return false;
	for (const raw of header.split(',')) {
		const [name, ...params] = raw.trim().toLowerCase().split(';');
		if (name !== 'gzip' && name !== '*') continue;
		const q = params.map((part) => part.trim()).find((part) => part.startsWith('q='));
		if (q && Number(q.slice(2)) === 0) continue;
		return true;
	}
	return false;
}

/** Append a token to Vary unless it is already there. */
export function appendVary(existing: string | null, token: string): string {
	const parts = (existing ?? '')
		.split(',')
		.map((part) => part.trim())
		.filter(Boolean);
	if (parts.some((part) => part.toLowerCase() === token.toLowerCase())) return parts.join(', ');
	return [...parts, token].join(', ');
}
