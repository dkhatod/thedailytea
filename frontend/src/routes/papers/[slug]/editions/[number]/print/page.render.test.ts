import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { PLACED } from '../../../../../../lib/server/fixtures';
import type { EditionPageData } from '../../../../../../lib/layout/types';
import type { EditionStampView } from '../../../../../../lib/layout/editionStamp';
import type { ReaderPagePlan } from '../../../../../../lib/curated/page-plan';
import Page from './+page.svelte';

const palette = { stock: '#fff', accent: '#000', paper: '#fff', ink: '#000', chalk: '#fff', soft: '#777' };
const plan: ReaderPagePlan = {
	schema_version: '1',
	edition_id: 'test',
	frame_id: 'a4',
	palette,
	pages: [{ n: 1, role: 'body', primitives: [] }]
};
const STAMP: EditionStampView = {
	status: 'match',
	complete: true,
	recipeRecorded: false,
	identityDigestPrefix: null,
	checks: [{ name: 'plan', state: 'pass' }],
	stages: [{ name: 'verify', state: 'pass' }],
	reasons: [{ kind: 'replay', code: 'recipe_unrecorded', label: 'Recipe not recorded', params: null, known: true }],
	local: false
};
const data = {
	slug: 'placed',
	edition: { ...PLACED, pagePlan: plan },
	editionId: 'test',
	previous: null,
	next: null,
	editions: [],
	hasMore: false,
	editionStamp: STAMP,
	printPlan: plan,
	homePrint: false
} as EditionPageData & { printPlan: ReaderPagePlan; homePrint: boolean };

function html(home: boolean): string {
	return render(Page, {
		props: {
			data: { ...data, homePrint: home },
			params: { slug: 'placed', number: '42' },
			form: null
		}
	}).body;
}

describe('the static print route', () => {
	it('prints the compact stamp once on the A4 route through PrintEdition', () => {
		const page = html(false);
		expect(page).toContain('curated-print-sheet');
		expect(page.match(/data-stamp-compact="true"/g)).toHaveLength(1);
		expect(page).toContain('Stored pages verified');
		expect(page).toContain('Not recorded');
	});

	it('prints the compact stamp on the home zine route too', () => {
		const page = html(true);
		expect(page).toContain('home-print-sheet');
		expect(page.match(/data-stamp-compact="true"/g)).toHaveLength(1);
		expect(page).toContain('Stored pages verified');
	});
});
