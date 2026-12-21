import { expect, test, type Page } from '@playwright/test';

/**
 * The geometry contract (docs/composition-engine.md, rule 9): a composed page
 * never clips. The fixture is a version-4 plan produced by the real solver, so
 * the browser is measured against composer numbers, not hand-written ones.
 *
 * Pictures are stubbed with a known SVG so the check never waits on a network
 * image and the intrinsic ratio is fixed.
 */
const EDITION = '/papers/columns/editions/1';
/** The page-contract fixture: the real solver's plan, with picture runs. */
const CONTRACT = '/papers/contract/editions/1';

const PHOTO = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675">
  <rect width="1200" height="675" fill="#cfc4ab"/>
  <circle cx="900" cy="220" r="120" fill="#f2e2b8"/>
  <path d="M0 480 L300 400 L600 500 L900 410 L1200 490 V675 H0 Z" fill="#8a7c62"/>
</svg>`;

async function openComposed(
	page: Page,
	baseURL: string | undefined,
	edition = EDITION
): Promise<void> {
	await page.route('https://picsum.photos/**', (route) =>
		route.fulfill({ contentType: 'image/svg+xml', body: PHOTO })
	);
	// The contract fixture keeps the real Substack and Ghost URLs; a stub keeps
	// the check off the network and fixes the intrinsic ratio.
	await page.route(/^https:\/\/(substackcdn|storage)\./, (route) =>
		route.fulfill({ contentType: 'image/svg+xml', body: PHOTO })
	);
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.setViewportSize({ width: 1600, height: 1200 });
	await page.goto(edition, { waitUntil: 'networkidle' });
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

test('no block leaves its cell, on any page', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const overflows = await page.evaluate(() => {
		const problems: string[] = [];
		for (const sheet of document.querySelectorAll<HTMLElement>('.placed-sheet')) {
			const pageKey = sheet.dataset.page ?? '?';
			for (const cell of sheet.querySelectorAll<HTMLElement>('[data-item]')) {
				const label = `${pageKey} ${cell.dataset.item}`;
				if (cell.scrollHeight > cell.clientHeight + 1) {
					problems.push(`${label}: content is ${cell.scrollHeight - cell.clientHeight}px taller than its cell`);
				}
				if (cell.scrollWidth > cell.clientWidth + 1) {
					problems.push(`${label}: content is ${cell.scrollWidth - cell.clientWidth}px wider than its cell`);
				}
				const box = cell.getBoundingClientRect();
				for (const child of cell.querySelectorAll<HTMLElement>('*')) {
					const rect = child.getBoundingClientRect();
					if (rect.height === 0) continue;
					if (rect.bottom > box.bottom + 1) {
						problems.push(`${label}: ${child.tagName.toLowerCase()} crosses the bottom of its cell`);
					}
					if (rect.right > box.right + 1) {
						problems.push(`${label}: ${child.tagName.toLowerCase()} crosses the right edge of its cell`);
					}
				}
			}
		}
		return problems;
	});

	expect(overflows).toEqual([]);
});

test('a measured picture draws the rows the composer charged', async ({ page, baseURL }) => {
	// A figure's height must be a length in page pixels. `--reader-leading` is a
	// unitless line-height multiplier, so a `calc()` against it is invalid and the
	// image falls back to its intrinsic ratio: that overflowed A5 by four rows.
	await openComposed(page, baseURL, CONTRACT);

	const figures = await page.evaluate(() => {
		const row = 26;
		return [...document.querySelectorAll<HTMLElement>('.placed-sheet figure')].map((figure) => {
			const sheet = figure.closest<HTMLElement>('.placed-sheet')?.dataset.page ?? '?';
			return {
				page: sheet,
				height: figure.offsetHeight,
				measured: figure.style.height !== '',
				row,
			};
		});
	});

	for (const figure of figures) {
		if (!figure.measured) continue; // the plate is drawn from its aspect ratio
		expect(
			figure.height % figure.row,
			`${figure.page}: a measured figure is ${figure.height}px, not a whole number of rows`
		).toBe(0);
		expect(figure.height).toBeLessThanOrEqual(14 * figure.row);
	}
});

test('no block leaves its cell, on the contract fixture too', async ({ page, baseURL }) => {
	await openComposed(page, baseURL, CONTRACT);

	const overflows = await page.evaluate(() => {
		const problems: string[] = [];
		for (const sheet of document.querySelectorAll<HTMLElement>('.placed-sheet')) {
			const pageKey = sheet.dataset.page ?? '?';
			for (const cell of sheet.querySelectorAll<HTMLElement>('[data-item]')) {
				const box = cell.getBoundingClientRect();
				for (const child of cell.querySelectorAll<HTMLElement>('*')) {
					const rect = child.getBoundingClientRect();
					if (rect.height === 0) continue;
					if (rect.bottom > box.bottom + 1) {
						problems.push(
							`${pageKey} ${cell.dataset.item}: ${child.tagName.toLowerCase()} crosses the bottom of its cell`
						);
					}
				}
			}
		}
		return problems;
	});

	expect(overflows).toEqual([]);
});

test('pictures keep their whole frame and never crop', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const images = await page.evaluate(() => {
		return [...document.querySelectorAll<HTMLImageElement>('.placed-sheet img')].map((img) => {
			const cell = img.closest<HTMLElement>('[data-item]')?.dataset.item ?? '?';
			return {
				cell,
				fit: getComputedStyle(img).objectFit,
				loaded: img.complete && img.naturalWidth > 0,
				border: getComputedStyle(img).borderTopWidth,
				inside: (() => {
					const rect = img.getBoundingClientRect();
					const box = img.closest<HTMLElement>('[data-item]')!.getBoundingClientRect();
					return rect.bottom <= box.bottom + 1 && rect.right <= box.right + 1;
				})()
			};
		});
	});

	expect(images.length).toBeGreaterThan(0);
	for (const image of images) {
		expect(image.loaded, `${image.cell}: the picture loaded`).toBe(true);
		expect(image.fit, `${image.cell}: contained, not cropped`).toBe('contain');
		expect(parseFloat(image.border), `${image.cell}: no frame around empty space`).toBe(0);
		expect(image.inside, `${image.cell}: the picture stays in its cell`).toBe(true);
	}
});

test('a story sets its body in columns and wraps a cut', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const columns = await page.evaluate(() => {
		const body = document.querySelector<HTMLElement>('.placed-sheet .story-body');
		// The cut prints in the continuation, where the second picture falls.
		const cut = document.querySelector<HTMLElement>('[data-page="A2"] .story-body figure.cut');
		const quote = document.querySelector<HTMLElement>('[data-page="A2"] .story-body blockquote');
		return {
			count: body ? getComputedStyle(body).columnCount : '0',
			cutFloat: cut ? getComputedStyle(cut).float : 'none',
			// A pull-quote interrupts every column, so a class without a rule
			// would silently leave it boxed inside one.
			quoteSpan: quote ? getComputedStyle(quote).columnSpan : 'none'
		};
	});

	expect(columns.count).toBe('2');
	expect(columns.cutFloat).toBe('left');
	expect(columns.quoteSpan).toBe('all');
});

test('a panel draws one header, one footer and picture tiles', async ({ page, baseURL }) => {
	await openComposed(page, baseURL);

	const panel = page.locator('.placed-sheet[data-page="B1"]');
	await expect(panel.locator('.panel-head')).toHaveCount(1);
	await expect(panel.locator('.panel-head')).toContainText('Watch');
	await expect(panel.locator('.panel-foot')).toHaveCount(1);
	await expect(panel.locator('[data-role="tile"]')).toHaveCount(3);
	await expect(panel.locator('[data-role="tile"] img')).toHaveCount(3);
});
