import { expect, test, type Page } from '@playwright/test';
import { visibleEdition } from './support/visible-edition';

/**
 * The measurement calibration (docs/composition-engine.md, "Proof"): the rows
 * the composer reserved are the rows the browser fills.
 *
 * The composer predicts a part's height from committed font metric tables, so
 * two things can silently drift: the page can print in a face the tables do not
 * describe (the browser then draws a different number of lines), and a block
 * cost can stop matching what CSS draws. Both show up here as a part that
 * overflows its cell or that leaves rows empty at the foot of the page.
 *
 * The fixture is the version-4 plan the real solver produced for
 * `harness-local/scratch/gen_v4_fixture.py`, so these are composer numbers.
 */
const EDITION = '/papers/columns/editions/1';
/** The sheet grid's row at the default type scale (docs/composition-engine.md). */
const ROW_PX = 26;

/**
 * Rows a placed part may leave unused. The composer sums block costs; CSS
 * balances columns and absorbs a float's area, so a part can end a line or two
 * short. A part that ends more than this short is over-reserved: the reader
 * sees a gap at the foot of the page.
 */
const FILLER_BUDGET_ROWS = 3;
// The measurement rounds each rect to 0.1px before dividing by the row height,
// so a slack within this many rows is below the resolution of the ruler, not
// content drift. One real drift is a whole line (1 row); a rounding artefact is
// a fraction of a pixel.
const ROUNDING_ROWS = 0.05;

const PHOTO = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675">
  <rect width="1200" height="675" fill="#cfc4ab"/>
</svg>`;

async function openComposed(page: Page, baseURL: string | undefined): Promise<void> {
	await page.route('https://picsum.photos/**', (route) =>
		route.fulfill({ contentType: 'image/svg+xml', body: PHOTO })
	);
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.setViewportSize({ width: 1600, height: 1200 });
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

test('the printed page sets type in the face the composer measured', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const type = await page.evaluate(() => {
		const body = document.querySelector<HTMLElement>('.placed-sheet .story-body');
		const headline = document.querySelector<HTMLElement>('.placed-sheet .story-headline');
		const bodyStyle = body ? getComputedStyle(body) : null;
		return {
			bodyFamily: bodyStyle?.fontFamily ?? '',
			bodySize: bodyStyle?.fontSize ?? '',
			bodyLeading: bodyStyle?.lineHeight ?? '',
			headlineFamily: headline ? getComputedStyle(headline).fontFamily : '',
			headlineWeight: headline ? getComputedStyle(headline).fontWeight : '',
			loaded: document.fonts.check('17px "Source Serif 4"')
		};
	});

	// The metric tables cover source-serif-4 at 400 and 700 only. If the page
	// falls back to a system face the line count it draws is not the one the
	// composer reserved, which is how clipping and filler both start.
	expect(type.loaded, 'Source Serif 4 is available to the page').toBe(true);
	expect(type.bodyFamily).toContain('Source Serif 4');
	expect(type.headlineFamily).toContain('Source Serif 4');
	expect(type.headlineWeight).toBe('700');
	expect(type.bodySize).toBe('17px');
	expect(type.bodyLeading).toBe('26px');
});

test('the front page prints a lead beside a rail, at the role sizes', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);
	const edition = await visibleEdition(page);

	const front = await edition.locator('.placed-sheet[data-page="A1"]').evaluate((sheet) => {
		const scale = sheet.getBoundingClientRect().height / sheet.offsetHeight;
		const cells = [...sheet.querySelectorAll<HTMLElement>('[data-item]')].map((cell) => {
			const headline = cell.querySelector<HTMLElement>('.story-headline');
			const box = cell.getBoundingClientRect();
			return {
				item: cell.dataset.item ?? '?',
				left: Math.round((box.left - sheet.getBoundingClientRect().left) / scale),
				top: Math.round((box.top - sheet.getBoundingClientRect().top) / scale),
				width: Math.round(box.width / scale),
				headlinePx: headline ? getComputedStyle(headline).fontSize : null,
				bodyPx: cell.querySelector('.story-body')
					? getComputedStyle(cell.querySelector('.story-body')!).fontSize
					: null,
				rail: cell.classList.contains('rail'),
				deck: cell.querySelector('.story-deck') !== null,
				byline: cell.querySelector('.story-byline') !== null
			};
		});
		return { cells, sheetWidth: Math.round(sheet.offsetWidth) };
	});

	// This plan states no head_px, so the head prints at the sheet's row size.
	// An invented 38px was the reader deciding what the plan had not stated.
	const lead = front.cells.find((cell) => cell.headlinePx === `${ROW_PX}px`);
	expect(lead, 'the lead prints a display headline').toBeTruthy();
	expect(lead!.deck, 'the lead prints its deck').toBe(true);
	expect(lead!.byline, 'the lead prints its byline').toBe(true);
	// A rail entry stands beside the lead: a narrow cell to its right, sharing
	// rows. This edition has no compact brief marker, so the head and body draw
	// the sheet's own numbers (3b8d072b, feeae4c3), not the retired 13 px rail
	// step. The compact step stays guarded in compact-brief.e2e.ts.
	const rail = front.cells.find(
		(cell) => cell.rail && cell.left > lead!.left + lead!.width - 2
	);
	expect(rail, 'a rail entry sits to the right of the lead').toBeTruthy();
	expect(rail!.width).toBeLessThan(lead!.width);
	expect(rail!.top).toBeGreaterThanOrEqual(lead!.top);
	expect(rail!.bodyPx, 'the rail body draws the sheet type').toBe('17px');
});

test('every placed part fills its reserved rows without leaving a gap', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const parts = await page.evaluate(() => {
		const measured: { part: string; reserved: number; used: number }[] = [];
		for (const sheet of document.querySelectorAll<HTMLElement>('.placed-sheet')) {
			const pageKey = sheet.dataset.page ?? '?';
			// The desk transform scales the sheet, so every rect is read back
			// through it; the grid's own row height is unscaled.
			const scale = sheet.getBoundingClientRect().height / sheet.offsetHeight;
			const grid = sheet.querySelector<HTMLElement>('.grid');
			if (!grid) continue;
			const rowPx = parseFloat(getComputedStyle(grid).gridTemplateRows.split(' ')[0]);
			for (const cell of sheet.querySelectorAll<HTMLElement>('[data-item]')) {
				if (!cell.querySelector('.story-body, figure, img')) continue;
				const box = cell.getBoundingClientRect();
				let bottom = box.top;
				for (const child of cell.querySelectorAll<HTMLElement>('*')) {
					const rect = child.getBoundingClientRect();
					if (rect.height > 0) bottom = Math.max(bottom, rect.bottom);
				}
				measured.push({
					part: `${pageKey} ${cell.dataset.item}`,
					reserved: Math.round((box.height / scale) * 10) / 10 / rowPx,
					used: Math.round(((bottom - box.top) / scale) * 10) / 10 / rowPx
				});
			}
		}
		return measured;
	});

	expect(parts.length).toBeGreaterThan(0);
	for (const part of parts) {
		const slack = part.reserved - part.used;
		expect(slack, `${part.part}: content overflows its ${part.reserved} reserved rows`).toBeGreaterThanOrEqual(-0.5);
		expect(
			slack,
			`${part.part}: ${slack.toFixed(1)} of ${part.reserved} reserved rows are empty`
		).toBeLessThanOrEqual(FILLER_BUDGET_ROWS + ROUNDING_ROWS);
	}
});
