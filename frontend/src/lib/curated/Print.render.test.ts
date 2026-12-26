import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { ReaderPagePlan } from './page-plan';
import Print from './Print.svelte';

const palette = {
	stock: '#fff',
	accent: '#000',
	paper: '#fff',
	ink: '#000',
	chalk: '#fff',
	soft: '#777'
};

const plan = (pages: number): ReaderPagePlan => ({
	schema_version: '1',
	edition_id: 'test',
	frame_id: 'a4',
	palette,
	pages: Array.from({ length: pages }, (_, index) => ({
		n: index + 1,
		role: 'body' as const,
		primitives: []
	}))
});

describe('print credit footer', () => {
	it('keeps the credit inside the last sheet, so it adds no sheet', () => {
		const html = render(Print, {
			props: {
				plan: plan(2),
				credits: [
					{ text: 'Data from Example', url: 'https://example.org/data' },
					{ text: 'Data from Example', url: 'https://example.org/data' }
				]
			}
		}).body;
		const sheets = [
			...html.matchAll(/<div class="[^"]*\bcurated-print-sheet\b[^"]*"[\s\S]*?<\/div>/g)
		].map((match) => match[0]);
		expect(sheets).toHaveLength(2);
		expect(sheets[1]).toContain('curated-print-credit');
		expect(sheets[1]).toContain('Data from Example');
		expect(html.match(/Data from Example/g)).toHaveLength(1);
		expect(html).toContain('href="https://example.org/data"');
		expect(html).toContain('rel="noopener noreferrer"');
		expect(html.match(/curated-print-credit/g)).toHaveLength(1);
	});

	it('draws no credit block when the edition states no credit', () => {
		const html = render(Print, { props: { plan: plan(1) } }).body;
		expect(html).not.toContain('curated-print-credit');
	});
});
