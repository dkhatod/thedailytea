import { describe, expect, it } from 'vitest';
import {
	appendVary,
	acceptsGzip,
	EDITION_HTML_CACHE_CONTROL,
	etagFor,
	ifNoneMatchMatches,
	PLAN_CACHE_CONTROL
} from './httpCache';

describe('HTTP validators and encoding (read-path-1)', () => {
	it('builds a strong ETag from the exact bytes', () => {
		const etag = etagFor('hello');
		expect(etag.startsWith('"') && etag.endsWith('"')).toBe(true);
		expect(etagFor('hello')).toBe(etag);
		expect(etagFor('hello!')).not.toBe(etag);
	});

	it('matches If-None-Match weakly, over lists, and for *', () => {
		const etag = etagFor('body');
		expect(ifNoneMatchMatches(etag, etag)).toBe(true);
		// If-None-Match compares weakly (RFC 9110 §13.1.2): both sides drop `W/`.
		expect(ifNoneMatchMatches(`W/${etag}`, etag)).toBe(true);
		expect(ifNoneMatchMatches(etag, `W/${etag}`)).toBe(true);
		expect(ifNoneMatchMatches(`"other", ${etag}`, etag)).toBe(true);
		expect(ifNoneMatchMatches('*', etag)).toBe(true);
		expect(ifNoneMatchMatches('"other"', etag)).toBe(false);
		expect(ifNoneMatchMatches(null, etag)).toBe(false);
		expect(ifNoneMatchMatches('', etag)).toBe(false);
	});

	it('accepts gzip only when the client allows it', () => {
		expect(acceptsGzip('gzip, br')).toBe(true);
		expect(acceptsGzip('br;q=1, gzip;q=0.5')).toBe(true);
		expect(acceptsGzip('*')).toBe(true);
		expect(acceptsGzip('gzip;q=0')).toBe(false);
		expect(acceptsGzip('gzip;q=0, *')).toBe(false);
		expect(acceptsGzip('*;q=0')).toBe(false);
		expect(acceptsGzip('*;q=0, gzip;q=0.5')).toBe(true);
		expect(acceptsGzip('identity')).toBe(false);
		expect(acceptsGzip(null)).toBe(false);
	});

	it('resolves gzip against the wildcard by the most specific coding (RFC 9110 §12.5.3)', () => {
		expect(acceptsGzip('gzip;q=0, *')).toBe(false);
		expect(acceptsGzip('gzip;q=0, *;q=1')).toBe(false);
		expect(acceptsGzip('identity;q=0, *')).toBe(true);
		expect(acceptsGzip('gzip;q=0.5, *;q=0')).toBe(true);
		expect(acceptsGzip('*;q=0')).toBe(false);
		expect(acceptsGzip('*')).toBe(true);
		expect(acceptsGzip('gzip;q=0.5')).toBe(true);
	});

	it('accepts only RFC 9110 q-value decimal grammar', () => {
		expect(acceptsGzip('GZIP')).toBe(true);
		expect(acceptsGzip('br, *')).toBe(true);
		for (const header of ['gzip;q=0.5', 'gzip;q=0.123', 'gzip;q=1', 'gzip;q=1.000']) {
			expect(acceptsGzip(header)).toBe(true);
		}
		for (const header of [
			'gzip;q=0x1',
			'gzip;q=.5',
			'gzip;q=0.1234',
			'gzip;q=1.001',
			'gzip;q=2'
		]) {
			expect(acceptsGzip(header)).toBe(false);
		}
	});

	it('appends Vary without clobbering an existing value', () => {
		expect(appendVary(null, 'Accept-Encoding')).toBe('Accept-Encoding');
		expect(appendVary('cookie', 'Accept-Encoding')).toBe('cookie, Accept-Encoding');
		expect(appendVary('Cookie, accept-encoding', 'Accept-Encoding')).toBe(
			'Cookie, accept-encoding'
		);
	});

	it('keeps the edition HTML private and the plan immutable', () => {
		expect(EDITION_HTML_CACHE_CONTROL).toContain('private');
		expect(EDITION_HTML_CACHE_CONTROL).toContain('stale-while-revalidate');
		expect(PLAN_CACHE_CONTROL).toBe('private, max-age=31536000, immutable');
	});
});
