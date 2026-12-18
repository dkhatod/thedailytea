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

/**
 * A strong ETag over the exact bytes sent — the one validator rule of the read path.
 *
 * Each content-coding is its own representation with its own singleton tag: the plan's
 * stored gzip bytes and canonical JSON bytes carry the API's strong per-encoding tags
 * (they differ), and SSR HTML hashes the gzip or identity bytes the hook actually sends
 * (RFC 9110 §8.8.3.3). No weak tag is minted here.
 */
export function etagFor(bytes: Uint8Array | string): string {
	return `"${createHash('sha256').update(bytes).digest('base64url')}"`;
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

/**
 * Whether the client accepts gzip (RFC 9110 explicit-vs-wildcard precedence).
 *
 * An explicit `gzip` entry, including `gzip;q=0`, beats the wildcard `*`; only when
 * `gzip` is unnamed does `*` decide. Repeated codings take the most permissive quality.
 * No header means no gzip.
 */
export function acceptsGzip(header: string | null): boolean {
	if (!header) return false;
	let gzipQ: number | null = null;
	let wildcardQ: number | null = null;
	for (const raw of header.split(',')) {
		const [coding, ...params] = raw.toLowerCase().split(';');
		const name = coding.trim();
		if (name !== 'gzip' && name !== '*') continue;
		const q = quality(params.map((part) => part.trim()));
		if (name === 'gzip') gzipQ = gzipQ === null ? q : Math.max(gzipQ, q);
		else wildcardQ = wildcardQ === null ? q : Math.max(wildcardQ, q);
	}
	if (gzipQ !== null) return gzipQ > 0;
	if (wildcardQ !== null) return wildcardQ > 0;
	return false;
}

const Q_VALUE = /^(?:0(?:\.\d{0,3})?|1(?:\.0{0,3})?)$/;

/** RFC 9110 qvalue decimals only; malformed literals read as 0 like the Python `_q_value`. */
function quality(params: string[]): number {
	const raw = params.find((part) => part.startsWith('q='));
	if (!raw) return 1;
	const value = raw.slice(2).trim();
	return Q_VALUE.test(value) ? Number(value) : 0;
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
