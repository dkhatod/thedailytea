import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Page from './Page.svelte';
import Print from './Print.svelte';
import type { Palette, ReaderPagePlan } from './page-plan';

const palette: Palette = {
	stock: '#efe6d2',
	accent: '#8a3a1d',
	accent_paper: '#8a3a1d',
	paper: '#efe6d2',
	ink: '#201912',
	chalk: '#efe6d2',
	soft: '#6f6656'
};

const plan: ReaderPagePlan = {
	schema_version: '16',
	edition_id: 'evening-fixture',
	frame_id: 'tabloid',
	frame_box: { width_px: 1000, height_px: 1414 },
	style_id: 'fixture_style',
	palette,
	print_palette: { ...palette, paper: '#fff', stock: '#fff', ink: '#000', chalk: '#fff' },
	pages: [{ n: 1, role: 'body', primitives: [] }]
};

describe('a data-only frame and style reach the real reader and print at 100%', () => {
	it('draws the page at the plan frame box and names its style', () => {
		const html = render(Page, {
			props: { page: plan.pages[0], plan, frame: { width_px: 1000, height_px: 1414 } }
		}).body;
		expect(html).toContain('data-style="fixture_style"');
		expect(html).toContain('width: 1000px');
		expect(html).toContain('height: 1414px');
		expect(html).toContain('--curated-face-display');
	});

	it('keeps the print sheet at the plan frame box too', () => {
		const html = render(Print, { props: { plan } }).body;
		expect(html).toContain('width: 1000px');
		expect(html).toContain('height: 1414px');
		expect(html).toContain('data-style="fixture_style"');
	});
});
