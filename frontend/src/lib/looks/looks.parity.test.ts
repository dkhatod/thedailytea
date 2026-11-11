/**
 * The backend table and the frontend list name the same looks (design §14 T2).
 *
 * The backend `LOOKS` table is the source of truth. This test reads it, so a
 * look added on one side only fails here instead of at render time.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { LOOK_NAMES } from './index';

const BACKEND = fileURLToPath(
	new URL('../../../../backend/app/composition/looks.py', import.meta.url)
);

function backendLookNames(): string[] {
	const source = readFileSync(BACKEND, 'utf8');
	const table = source.slice(source.indexOf('LOOKS: Mapping'), source.indexOf('DEFAULT_LOOKS'));
	return [...table.matchAll(/^\s{4}"(\w+)": Look\(/gm)].map((match) => match[1]);
}

describe('look registry parity', () => {
	it('reads the backend table', () => {
		// A parse that silently found nothing would prove nothing.
		expect(backendLookNames().length).toBeGreaterThanOrEqual(6);
	});

	it('names the same looks on both sides', () => {
		expect([...LOOK_NAMES].sort()).toEqual(backendLookNames().sort());
	});
});
