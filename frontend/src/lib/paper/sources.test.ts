import { describe, expect, it } from 'vitest';
import {
	asSourceResult,
	errorNote,
	feedHost,
	findStarter,
	lastSuccessText,
	statusLabel
} from './sources';

const base = { health: 'ok', last_run_status: 'ok', last_run_error: null };

describe('status label', () => {
	it('names each health in a word', () => {
		expect(statusLabel({ ...base })).toBe('OK');
		expect(statusLabel({ ...base, health: 'degraded' })).toBe('Retrying');
		expect(statusLabel({ ...base, health: 'failed' })).toBe('Failing');
		expect(statusLabel({ health: 'unknown', last_run_status: null })).toBe('Not fetched');
	});
});

describe('error note', () => {
	it('says nothing for a healthy source', () => {
		expect(errorNote({ ...base })).toBeNull();
	});

	it('says a timeout will be retried while the source is retrying', () => {
		expect(
			errorNote({
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'timeout'
			})
		).toBe('Timed out. It will be tried again before your next edition.');
	});

	it('does not promise a retry for a problem the reader must fix', () => {
		expect(
			errorNote({
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'not_found'
			})
		).toBe('Address not found. Check it in Settings.');
	});

	it('does not promise a retry once the source is failing', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'timeout'
			})
		).toBe('Timed out.');
	});

	it('has a fallback for a code it does not know', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'something_new'
			})
		).toBe('Could not be fetched.');
	});
});

describe('last successful fetch', () => {
	it('says Never before the first success', () => {
		expect(lastSuccessText(null, () => 'x')).toBe('Never');
	});

	it('formats a time with the given formatter', () => {
		expect(lastSuccessText('2026-10-23T10:00:00Z', (d) => String(d.getUTCHours()))).toBe('10');
	});
});

describe('feed host', () => {
	it('shows the host, and nothing for a missing or broken url', () => {
		expect(feedHost('https://platformer.news/feed')).toBe('platformer.news');
		expect(feedHost(null)).toBe('');
		expect(feedHost('nope')).toBe('');
	});
});

describe('finding a catalog entry', () => {
	const catalog = [
		{
			alias: 'platformer',
			name: 'Platformer',
			genre: 'technology',
			feed_url: 'https://platformer.news/feed'
		}
	];

	it('matches by name or alias, ignoring case and spaces', () => {
		expect(findStarter(catalog, ' platformer ')?.name).toBe('Platformer');
		expect(findStarter(catalog, 'PLATFORMER')?.alias).toBe('platformer');
	});

	it('does not match a partial name or an empty entry', () => {
		expect(findStarter(catalog, 'plat')).toBeUndefined();
		expect(findStarter(catalog, '')).toBeUndefined();
	});
});

describe('reading a page form result', () => {
	it('keeps results about sources', () => {
		const added = { action: 'addSource', added: 'Platformer', created: true };
		expect(asSourceResult(added)).toBe(added);
		expect(asSourceResult({ action: 'removeSource', removed: 'x' })).not.toBeNull();
		expect(asSourceResult({ action: 'fetchNow', id: 's', finished: true })).not.toBeNull();
	});

	it('ignores another action, an empty form and nothing', () => {
		expect(asSourceResult({ action: 'generate', message: 'no' })).toBeNull();
		expect(asSourceResult({})).toBeNull();
		expect(asSourceResult(null)).toBeNull();
		expect(asSourceResult(undefined)).toBeNull();
	});
});
