import { describe, expect, it } from 'vitest';
import { selectedSources } from './selection';

const source = { id: '1', alias: 'demo', name: 'Demo', tags: [], channels: [] };

describe('selected sources', () => {
	it('keeps off-page and missing aliases visible in draft order', () => {
		expect(selectedSources(['missing', 'demo'], [source])).toEqual([
			{ alias: 'missing', name: 'missing', missing: true },
			{ alias: 'demo', name: 'Demo', missing: false }
		]);
	});
});
