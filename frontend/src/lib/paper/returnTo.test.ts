import { describe, expect, it } from 'vitest';
import { safeReturnPath, withQuery } from './returnTo';

describe('the path an action returns to', () => {
	it('accepts a path on this site', () => {
		expect(safeReturnPath('/onboarding?step=sources')).toBe('/onboarding?step=sources');
		expect(safeReturnPath('/sources')).toBe('/sources');
	});

	it('refuses anything that could leave the site or is not a path', () => {
		for (const bad of [
			'https://evil.example/',
			'//evil.example/x',
			'/\\evil.example',
			'javascript:alert(1)',
			'onboarding',
			'',
			'/a\nb',
			'/' + 'x'.repeat(600),
			null,
			undefined,
			42
		]) {
			expect(safeReturnPath(bad)).toBeNull();
		}
	});
});

describe('adding query parameters', () => {
	it('keeps what is there and sets the new ones', () => {
		expect(withQuery('/onboarding?step=sources', { setup: 'youtube', link: 'a b' })).toBe(
			'/onboarding?step=sources&setup=youtube&link=a+b'
		);
		expect(withQuery('/sources', { setup: 'anilist' })).toBe('/sources?setup=anilist');
	});
});
