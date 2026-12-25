import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { components } from '../../lib/api/generated/client';
import Page from './Page.svelte';
import { frameOf, type ReaderPagePlan, type ReaderPrimitive } from './page-plan';

type WirePage = components['schemas']['ReaderPage'];
type WirePlan = components['schemas']['ReaderPagePlan'];

const TITLE: ReaderPrimitive = {
	type: 'text',
	x_px: 74,
	y_px: 107,
	w_px: 646,
	h_px: 102,
	role: 'title',
	size_px: 52,
	lines: [{ text: 'Representative wire', width_px: 300 }]
};

const REPRESENTATIVE: ReaderPagePlan & { page_count: number } = {
	schema_version: '15',
	edition_id: 'representative-edition',
	frame_id: 'a4',
	palette: {
		stock: '#f2eee4',
		accent: '#876223',
		paper: '#f7f4ec',
		ink: '#1b221f',
		chalk: '#efe9db',
		soft: '#616561'
	},
	pages: [
		{
			n: 1,
			role: 'body',
			section: 'lead',
			stock: false,
			blocks: [
				{
					group_id: 'representative:0',
					item_id: 'representative-item',
					part: 1,
					of_parts: 1
				}
			],
			refs: { 'representative-item': 1 },
			primitives: [TITLE]
		}
	],
	page_count: 1
};

describe('the reader wire schema', () => {
	it('matches the generated wire types and draws its representative page', () => {
		const plan: Pick<
			WirePlan,
			'schema_version' | 'edition_id' | 'frame_id' | 'page_count' | 'palette'
		> = REPRESENTATIVE;
		const page: Pick<WirePage, 'n' | 'role' | 'section' | 'stock' | 'blocks' | 'refs'> =
			REPRESENTATIVE.pages[0];
		const body = render(Page, {
			props: {
				page: REPRESENTATIVE.pages[0],
				plan: REPRESENTATIVE,
				frame: frameOf(REPRESENTATIVE),
				first: true,
				interactive: true,
				interactiveItems: ['representative-item']
			}
		}).body;

		expect(plan.page_count).toBe(1);
		expect(page.section).toBe('lead');
		expect(body).toContain('Representative wire');
	});
});
