/**
 * The rank menu and the backend registry name the same three rankers.
 *
 * `app/rankers/__init__.py` is the source of truth, and every ranker writes its
 * own reason code, so a name the surface offers that the backend does not know
 * would fail a save with `bad_value`. This test reads the registry.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { DEFAULT_RANK, RANK_CHOICES } from './layout';

const RANKERS = fileURLToPath(
	new URL('../../../../backend/app/rankers/__init__.py', import.meta.url)
);

function backendRankerNames(): string[] {
	const source = readFileSync(RANKERS, 'utf8');
	const start = source.indexOf('RANKERS: dict[str, Ranker] = {');
	const end = source.indexOf('}', start);
	return [...source.slice(start, end).matchAll(/^\s{4}"([a-z_]+)":/gm)].map((match) => match[1]);
}

describe('rank parity', () => {
	it('reads the backend registry', () => {
		expect(backendRankerNames().length).toBeGreaterThanOrEqual(3);
	});

	it('offers exactly the rankers the backend has', () => {
		expect(RANK_CHOICES.map((choice) => choice.value).sort()).toEqual(
			backendRankerNames().sort()
		);
	});

	it('names a default the backend also knows', () => {
		expect(backendRankerNames()).toContain(DEFAULT_RANK);
	});

	it('gives every ranker a label and a one-line reason it is worth choosing', () => {
		for (const choice of RANK_CHOICES) {
			expect(choice.label.length).toBeGreaterThan(0);
			expect(choice.hint.length).toBeGreaterThan(0);
		}
	});
});
