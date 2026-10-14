import { describe, expect, it } from 'vitest';
import { editionRows, sourceErrorText } from './types';

describe('edition list parsing', () => {
	it('accepts a bare array and a cursor page', () => {
		const row = { id: 'e1', number: 1 };
		expect(editionRows([row])).toEqual([row]);
		expect(editionRows({ items: [row], next: null })).toEqual([row]);
	});

	it('treats anything else as empty', () => {
		expect(editionRows(null)).toEqual([]);
		expect(editionRows({ detail: 'Not Found' })).toEqual([]);
	});
});

describe('source failure text', () => {
	it('maps typed failures to plain words', () => {
		expect(sourceErrorText('unreachable')).toBe('could not be reached');
		expect(sourceErrorText(null)).toBe('is unavailable');
		expect(sourceErrorText('something_new')).toBe('is unavailable');
	});
});
