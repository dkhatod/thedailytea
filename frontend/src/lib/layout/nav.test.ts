import { describe, expect, it } from 'vitest';
import { isCurrent, navLinks } from './nav';

describe('primary navigation', () => {
	it('makes Extensions a primary destination with its own path', () => {
		const extensions = navLinks.find((link) => link.href === '/extensions');
		expect(extensions).toMatchObject({ href: '/extensions', label: 'Extensions', path: '/extensions' });
		expect(navLinks.map((link) => link.label)).toEqual([
			'Home',
			'My Sources',
			'Archive',
			'Extensions',
			'Profile'
		]);
	});

	it('marks Extensions current only on its own route', () => {
		const extensions = navLinks.find((link) => link.href === '/extensions');
		expect(extensions).toBeTruthy();
		expect(isCurrent('/extensions', extensions!)).toBe(true);
		expect(isCurrent('/home', extensions!)).toBe(false);
	});
});
