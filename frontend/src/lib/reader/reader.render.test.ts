import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { PLACED } from '../server/fixtures';
import Reader from './Reader.svelte';
import ReaderChrome from './ReaderChrome.svelte';
import SheetGallery from './SheetGallery.svelte';
import CoverPage from './CoverPage.svelte';
import type { DrawnPage } from '../layout/page';
import type { PageBox } from '../layout/types';
import type { EditionStampView } from '../layout/editionStamp';

const GRID: PageBox = {
	columns: 12,
	gutter_px: 12,
	content_width_px: 674,
	content_height_px: 987,
	size_px: 17,
	row_px: 26,
	rows: 37
};

function blankPage(key: string): DrawnPage {
	return { key, sectionKey: 'front', items: [], mastheadRows: 0, sectionStart: true };
}

describe('the magazine cover', () => {
	const PAGE = { w: 794, h: 1123 };

	function cover(count: number) {
		const pages = Array.from({ length: count }, (_, index) => blankPage(`A${index + 1}`));
		return render(CoverPage, {
			props: { edition: PLACED, pages, pageSize: PAGE, grid: GRID, onOpen: () => {} }
		}).body;
	}

	it('prints one thumbnail per page', () => {
		expect((cover(5).match(/<button/g) ?? []).length).toBe(5);
	});

	it('keeps the grid still while the paper fits', () => {
		expect(cover(8)).not.toContain('data-cover-grid');
	});

	it('makes the grid scrollable when the paper cannot fit', () => {
		const html = cover(30);
		expect(html).toContain('data-cover-grid');
		expect((html.match(/<button/g) ?? []).length).toBe(30);
	});
});

describe('the placed sheets', () => {
	it('sit on the desk by transform, so the glide stays on the compositor', () => {
		const pages = [blankPage('A1'), blankPage('A2')];
		const markup = render(SheetGallery, {
			props: {
				sheets: [
					{ key: 'A1', x: 0, y: 0, w: 794, h: 1123 },
					{ key: 'A2', x: 818, y: 0, w: 794, h: 1123 }
				],
				pages,
				pageIndex: (key: string) => pages.findIndex((page) => page.key === key),
				edition: PLACED,
				grid: GRID,
				focus: false,
				activeKeys: [],
				labelVisible: false,
				targetKey: null,
				glide: true
			}
		}).body;
		expect(markup).toContain('transform: translate3d(818px, 0px, 0)');
		expect(markup).not.toContain('left: 818px');
	});
});

describe('reader chrome', () => {
	it('does not float quiet-section notices over a populated paper', () => {
		const screenChrome = render(ReaderChrome, {
			props: { edgeHint: null, edgeSide: 'left', flash: null, help: '' }
		}).body;
		expect(screenChrome).not.toContain('Quiet today');
		expect(screenChrome).not.toContain('Nothing else in this window.');
	});
});

describe('the edition without JavaScript', () => {
	const STAMP: EditionStampView = {
		status: 'match',
		complete: true,
		recipeRecorded: false,
		identityDigestPrefix: null,
		checks: [{ name: 'plan', state: 'pass' }],
		stages: [{ name: 'verify', state: 'pass' }],
		reasons: [
			{
				kind: 'replay',
				code: 'recipe_unrecorded',
				label: 'Recipe not recorded',
				params: null,
				known: true
			}
		],
		local: false
	};

	it('still renders every story on the server', () => {
		const markup = render(Reader, {
			props: {
				data: { slug: 'demo', edition: PLACED, previous: null, next: null, editions: [], hasMore: false }
			}
		}).body;
		const titles = PLACED.items.map((entry) => entry.title).filter((title): title is string => !!title);
		expect(titles.length).toBeGreaterThan(0);
		for (const title of titles) expect(markup).toContain(title);
	});

	it('renders the render-receipt stamp in the fallback and print outputs on the server', () => {
		const markup = render(Reader, {
			props: {
				data: {
					slug: 'demo',
					edition: PLACED,
					editionStamp: STAMP,
					previous: null,
					next: null,
					editions: [],
					hasMore: false
				}
			}
		}).body;
		expect(markup).toContain('data-stamp-status="match"');
		expect(markup).toContain('Stored pages verified');
		expect(markup).toContain('data-stamp-compact="true"');
		expect(markup).toContain('data-reason-code="recipe_unrecorded"');
	});
});
