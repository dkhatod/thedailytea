import { describe, expect, it } from 'vitest';

import Article from './Article.svelte';
import Photo from './Photo.svelte';
import { rendererFor } from './index';

describe('rendererFor', () => {
	it('normalizes a versioned stored type to the registry row renderer', () => {
		expect(rendererFor('photo@1')).toBe(Photo);
		expect(rendererFor('photo')).toBe(Photo);
	});

	it('uses the generated fallback renderer for an unknown type', () => {
		expect(rendererFor('package_delivery@1')).toBe(Article);
	});
});
