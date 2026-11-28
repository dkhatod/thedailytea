import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * The outline and the drawn page (ADR-0043; TASK-DK0104).
 *
 * The preview is a real compose against the fake API, so this file proves the
 * three things the task promises: the drawing appears at the paper's geometry,
 * a printed block is the handle for its own controls, and the open section is a
 * link. The compose policy itself is unit-tested in lib/settings/preview.test.ts.
 */
// A paper of its own, so a parallel spec's reset cannot land mid-test.
const PROFILE = '00000000-0000-4000-8000-000000000006';

test.beforeEach(async ({ context, request }) => {
	await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

/**
 * The open block's "Look, width and size" disclosure (ADR-0076): the look, the
 * width and the size live under it, not beside it.
 */
function lookAndWidth(page: import('@playwright/test').Page) {
	return page.locator('.block-body[data-open="true"]').getByTestId('block-geometry');
}

/**
 * The tiles are not in the page until the disclosure opens. This opens it when
 * it is shut, for the path where the reader gets there by hand.
 */
async function openLookAndWidth(page: import('@playwright/test').Page) {
	const disclosure = lookAndWidth(page);
	await expect(disclosure).toBeVisible();
	if ((await disclosure.getAttribute('aria-expanded')) !== 'true') await disclosure.click();
	await expect(disclosure).toHaveAttribute('aria-expanded', 'true');
}

test('draws the paper beside its outline, at the paper’s own grid', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const preview = page.getByTestId('drawn-preview');
	await expect(preview).toHaveAttribute('data-status', /ready|slow/, { timeout: 10_000 });
	// The drawing is the composed draft: the fake paper places items on a page.
	await expect(preview.getByTestId('block-handle').first()).toBeVisible();
	await expect(preview.getByTestId('preview-status')).toContainText('Select a block to shape it');
	// The first section opens with the paper, and the outline stays available.
	const outline = page.getByTestId('outline');
	await expect(outline.getByTestId('section-card')).toHaveCount(2);
	await expect(outline.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'true');
	await outline.getByTestId('outline-open').nth(1).click();
	await expect(outline.getByTestId('outline-open').nth(1)).toHaveAttribute('aria-expanded', 'true');
});

test('a block on the drawing is the handle for that block’s controls', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const handle = page.getByTestId('drawn-preview').getByTestId('block-handle').first();
	// The drawing names its target, so a reader on a screen reader knows it too.
	await expect(handle).toHaveAccessibleName('Lead story: edit its look and width');
	await handle.click();

	// Selecting a block opens its section, and the controls for that block are
	// the ones the reader lands on: the block is open, marked as chosen, and the
	// look and width are already unfolded — the handle keeps the promise its
	// name makes, so no second click stands between the name and the pickers.
	await expect(page.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'true');
	await expect(handle).toHaveAttribute('aria-pressed', 'true');
	await expect(lookAndWidth(page)).toHaveAttribute('aria-expanded', 'true');
	await expect(page.getByRole('radio', { name: 'Lead story: Automatic' })).toBeVisible();
	await expect(page).toHaveURL(/\?section=/);
});

test('the open section is a link, so it survives a reload and a share', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	// Opening the second section puts it in the URL.
	await page.getByTestId('outline-open').nth(1).click();
	await expect(page).toHaveURL(/\?section=latest/);
	await expect(page.getByTestId('outline-open').nth(1)).toHaveAttribute('aria-expanded', 'true');
	await expect(page.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'false');

	// A reload, and the deep link, both land on that section.
	await page.reload();
	await expect(page.getByTestId('outline-open').nth(1)).toHaveAttribute('aria-expanded', 'true');
	await page.goto(`/papers/${PROFILE}/settings?section=front`);
	await expect(page.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'true');

	// A section that is not in the paper falls back to the first one, not to an
	// empty page.
	await page.goto(`/papers/${PROFILE}/settings?section=nonsense`);
	await expect(page.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'true');
});

test('a look change redraws the paper without a save', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const preview = page.getByTestId('drawn-preview');
	await expect(preview).toHaveAttribute('data-status', 'ready', { timeout: 10_000 });
	const drawn = await preview.getByTestId('drawn-sheet').screenshot();

	await page.getByTestId('outline-open').first().click();
	await page.getByTestId('section-folio').first().getByText('Layout & appearance', { exact: true }).click();
	await page.getByTestId('section-folio').first().getByRole('button', { name: /^Lead story/ }).click();
	await openLookAndWidth(page);
	await page.getByRole('radio', { name: 'Lead story: Headlines' }).check();
	// A compose answers the edit; the drawing is a different picture of the page.
	await expect(preview).toHaveAttribute('data-status', 'ready', { timeout: 10_000 });
	await expect
		.poll(async () => (await preview.getByTestId('drawn-sheet').screenshot()).equals(drawn), {
			timeout: 10_000
		})
		.toBe(false);
});
