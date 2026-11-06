import { expect, test } from '@playwright/test';

/**
 * Paper settings: the page (TASK-DK0121, ADR-0047).
 *
 * A paper prints on a page, and this surface is where a reader says which one.
 * The composer reads `layout.type`, so these cases prove the whole path and not
 * just the form: the size and margins save, a page the composer cannot print is
 * refused with the field named, and the drawn preview follows the draft instead
 * of waiting for a save.
 *
 * The last case is a regression, not a feature: a paper saved before ADR-0046
 * still carries `feed.types`, which the validator refuses. The preview answered
 * 422 for it and the pane said only "unavailable".
 */
const PROFILE = '00000000-0000-4000-8000-000000000007';
const LEGACY_PROFILE = '00000000-0000-4000-8000-000000000008';

test.beforeEach(async ({ context, request }) => {
	for (const profile of [PROFILE, LEGACY_PROFILE]) {
		await request.post(`http://localhost:4180/__layout-reset?profile=${profile}`, {
			headers: { cookie: 'tdt_session=e2e' }
		});
	}
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});

/** Bring the page group of the rail into view, open. */
async function openPage(page: import('@playwright/test').Page) {
	const group = page.getByTestId('page-settings');
	await group.scrollIntoViewIfNeeded();
	await expect(group).toBeVisible();
	if ((await group.getAttribute('open')) === null) await group.locator(':scope > summary').click();
}

test('the page saves its size and margins, and a reload keeps them', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	// The stored page is the composer's default: A4 with 18 / 16 / 10 / 16 mm.
	await openPage(page);
	await expect(page.getByTestId('page-shape')).toContainText('A4 · 178 × 269 mm');
	await expect(page.getByLabel('Head margin')).toHaveValue('18');
	await expect(page.getByLabel('Left margin')).toHaveValue('16');

	await openPage(page);
	await page.getByRole('radio', { name: /US Letter/ }).check();
	await page.getByLabel('Head margin').fill('30');
	await page.getByLabel('Left margin').fill('24');
	// The summary follows the draft, before anything is saved.
	await expect(page.getByTestId('page-shape')).toContainText('US Letter · 176 × 239 mm');
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');

	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved');

	await page.reload();
	await openPage(page);
	await expect(page.getByTestId('page-shape')).toContainText('US Letter · 176 × 239 mm');
	await openPage(page);
	await expect(page.getByRole('radio', { name: /US Letter/ })).toBeChecked();
	await expect(page.getByLabel('Head margin')).toHaveValue('30');
	await expect(page.getByLabel('Left margin')).toHaveValue('24');
});

test('a margin the composer cannot print is refused, naming the field', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await openPage(page);
	await page.getByLabel('Right margin').fill('60');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('settings-error')).toHaveText(
		'Page: the right margin must be 10 to 40 mm.'
	);
	// The draft is still there to correct, and nothing was written.
	await expect(page.getByLabel('Right margin')).toHaveValue('60');
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');
});

test('the draft the composer is asked about carries the page', async ({ page }) => {
	// The preview is a real compose, so "the drawing follows the page" is the same
	// claim as "the request carries it". Reading the request is the honest proof:
	// the double cannot compose, and a page count it invented would prove nothing.
	const drafts: { layout?: { type?: { page?: string; margin_mm?: { top?: number } } } }[] = [];
	await page.route('**/settings/preview', async (route) => {
		const body = route.request().postDataJSON();
		if (body) drafts.push(body);
		await route.continue();
	});

	await page.goto(`/papers/${PROFILE}/settings`);
	// The drawing is there: the pane's caption counts what it placed.
	await expect(page.getByTestId('preview-status')).toContainText('items placed');
	await expect(page.getByTestId('drawn-empty')).toHaveCount(0);

	await openPage(page);
	await page.getByRole('radio', { name: /US Letter/ }).check();
	await page.getByLabel('Head margin').fill('30');

	await expect
		.poll(() => drafts.some((draft) => draft.layout?.type?.margin_mm?.top === 30))
		.toBe(true);
	const sent = drafts.at(-1)?.layout?.type;
	expect(sent?.page).toBe('letter');
	expect(sent?.margin_mm?.top).toBe(30);
});

test('a paper saved before kinds were dropped still previews', async ({ page }) => {
	await page.goto(`/papers/${LEGACY_PROFILE}/settings`);
	// It draws the paper rather than the pane's failure sentence, because the
	// draft that goes to the composer no longer carries `feed.types`.
	// The drawing is there: the pane's caption counts what it placed.
	await expect(page.getByTestId('preview-status')).toContainText('items placed');
	await expect(page.getByTestId('drawn-empty')).toHaveCount(0);
});
