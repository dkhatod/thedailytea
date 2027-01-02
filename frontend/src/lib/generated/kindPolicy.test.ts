import { describe, expect, it } from 'vitest';

import { KIND_FALLBACK_RENDERER, kindKey, labelForType, rendererForType } from './kindPolicy';

describe('generated kind policy lookup', () => {
	it('normalizes a versioned stored type to its kind word', () => {
		expect(kindKey('festival@1')).toBe('festival');
		expect(kindKey('photo')).toBe('photo');
	});

	it('selects the row renderer and label for a versioned type', () => {
		expect(rendererForType('photo@1')).toBe('photo');
		expect(rendererForType('status_event@2')).toBe('status_event');
		expect(labelForType('article@1')).toBe('Writing');
	});

	it('falls back for an unknown type and keeps its word', () => {
		expect(rendererForType('package_delivery@1')).toBe(KIND_FALLBACK_RENDERER);
		expect(labelForType('festival@1')).toBe('Festival');
		expect(labelForType('')).toBe('');
	});
});
