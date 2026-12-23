import { createHash } from 'node:crypto';

export const EDITION_HTML_CACHE_CONTROL = 'private, max-age=300, stale-while-revalidate=86400';
export const PLAN_CACHE_CONTROL = 'private, max-age=31536000, immutable';

export function etagFor(bytes: Uint8Array | string): string {
	return `"${createHash('sha256').update(bytes).digest('base64url')}"`;
}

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

const Q_VALUE = /^(?:0(?:\.\d{0,3})?|1(?:\.0{0,3})?)$/;

function quality(params: string[]): number {
	const raw = params.find((part) => part.startsWith('q='));
	if (!raw) return 1;
	const value = raw.slice(2).trim();
	return Q_VALUE.test(value) ? Number(value) : 0;
}

export function acceptsCoding(header: string | null, coding: string): boolean {
	if (!header) return false;
	let explicitQ: number | null = null;
	let wildcardQ: number | null = null;
	for (const raw of header.split(',')) {
		const [namePart, ...params] = raw.toLowerCase().split(';');
		const name = namePart.trim();
		if (name !== coding && name !== '*') continue;
		const q = quality(params.map((part) => part.trim()));
		if (name === coding) explicitQ = explicitQ === null ? q : Math.max(explicitQ, q);
		else wildcardQ = wildcardQ === null ? q : Math.max(wildcardQ, q);
	}
	if (explicitQ !== null) return explicitQ > 0;
	if (wildcardQ !== null) return wildcardQ > 0;
	return false;
}

export function acceptsGzip(header: string | null): boolean {
	return acceptsCoding(header, 'gzip');
}

export function acceptsBrotli(header: string | null): boolean {
	return acceptsCoding(header, 'br');
}

export function appendVary(existing: string | null, token: string): string {
	const parts = (existing ?? '')
		.split(',')
		.map((part) => part.trim())
		.filter(Boolean);
	if (parts.some((part) => part.toLowerCase() === token.toLowerCase())) return parts.join(', ');
	return [...parts, token].join(', ');
}
