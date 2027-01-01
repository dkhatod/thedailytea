import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

function source(relative: string): string {
	return readFileSync(new URL(relative, import.meta.url), 'utf8');
}

describe('atlas motion stops under prefers-reduced-motion', () => {
	it('covers the night window glow with the reduced-motion selector', () => {
		const chart = source('./AtlasChart.svelte');
		const reduceLine = chart.split('\n').find((line) => line.includes('@media (prefers-reduced-motion: reduce)'));
		expect(reduceLine, 'AtlasChart needs a prefers-reduced-motion: reduce block').toBeTruthy();
		expect(reduceLine, 'the reduce block must include the more specific .night .win selector').toContain('.night .win');
	});

	it('stops the atlas control transitions from the shared atlas reduce rule', () => {
		const motion = source('./atlas-motion.css');
		expect(motion).toMatch(/@media\s*\(prefers-reduced-motion:\s*reduce\)/);
		expect(motion).toContain('.atlas *');
		expect(motion).toMatch(/animation:\s*none\s*!important/);
		expect(motion).toMatch(/transition:\s*none\s*!important/);
		const layout = source('../../routes/layout.css');
		expect(layout).toContain("import '../lib/atlas/atlas-motion.css'");
	});
});
