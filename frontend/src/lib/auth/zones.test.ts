import { describe, expect, it } from 'vitest';
import { timezoneOptions } from './zones';

describe('timezoneOptions', () => {
	it('lists UTC once when the platform already includes it (newer ICU)', () => {
		expect(timezoneOptions('', ['UTC', 'America/New_York'])).toEqual([
			'UTC',
			'America/New_York'
		]);
	});

	it('adds UTC when the platform omits it (older ICU)', () => {
		expect(timezoneOptions('', ['America/New_York'])).toEqual(['UTC', 'America/New_York']);
	});

	it('returns the platform list unchanged when the detected zone is known', () => {
		expect(timezoneOptions('America/New_York', ['UTC', 'America/New_York'])).toEqual([
			'UTC',
			'America/New_York'
		]);
	});

	it('prepends a detected zone the platform list lacks', () => {
		expect(timezoneOptions('Mars/Olympus_Mons', ['UTC', 'America/New_York'])).toEqual([
			'Mars/Olympus_Mons',
			'UTC',
			'America/New_York'
		]);
	});
});
