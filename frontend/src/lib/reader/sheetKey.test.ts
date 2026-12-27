import { describe, expect, it } from 'vitest';
import { sheetKeyOf } from './sheetKey';

describe('the sheet camera key', () => {
	it('prefers the sheet wrapper key over the plan page number inside it', () => {
		const wrapper = { getAttribute: (name: string) => (name === 'data-sheet' ? 'P1' : null) };
		const page = {
			getAttribute: (name: string) => (name === 'data-page' ? '1' : null),
			closest: (selector: string) =>
				selector === '[data-sheet], [data-page]'
					? page
					: selector === '[data-sheet]'
						? wrapper
						: selector === '[data-page]'
							? page
							: null
		};
		expect(sheetKeyOf(page as unknown as Element)).toBe('P1');
	});

	it('keeps the bare data-page key when no sheet wrapper exists', () => {
		const page = {
			getAttribute: (name: string) => (name === 'data-page' ? 'A1' : null),
			closest: (selector: string) =>
				selector === '[data-sheet], [data-page]' || selector === '[data-page]' ? page : null
		};
		expect(sheetKeyOf(page as unknown as Element)).toBe('A1');
	});
});
