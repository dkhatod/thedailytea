import { expect, test } from '@playwright/test';

/**
 * Paper settings as a dialog (ADR-0043; TASK-DK0104).
 *
 * The point of the ADR's first decision is that this is the *same* surface, so
 * what is worth proving here is the container: it opens from the shelf, reads a
 * named paper, saves through the same endpoint as the page, closes on Escape,
 * and gives focus back to the button that opened it.
 */
// The shelf opens the reader's own paper, which the double names PROFILE.
const PROFILE = '00000000-0000-4000-8000-000000000001';

const reset = (request: import('@playwright/test').APIRequestContext) =>
	request.post(`http://localhost:4180/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});

test.beforeEach(async ({ context, request }) => {
	await reset(request);
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});

test.afterEach(async ({ request }) => {
	// Leave the paper as it was found: other files read it.
	await reset(request);
});

const open = async (page: import('@playwright/test').Page) => {
	await page.goto('/home');
	const trigger = page.getByRole('button', { name: 'Shape this paper' });
	await trigger.click();
	await expect(page.getByRole('dialog', { name: 'Paper settings' })).toBeVisible();
	return trigger;
};

test('opens the paper from the shelf, as the same surface the page renders', async ({ page }) => {
	const trigger = await open(page);
	const dialog = page.getByRole('dialog', { name: 'Paper settings' });
	// The paper names itself, and the outline and drawing are both there.
	await expect(dialog).toContainText('Paper settings');
	await expect(dialog.getByTestId('outline')).toBeVisible();
	await expect(dialog.getByTestId('drawn-preview')).toBeVisible();
	await expect(dialog.getByTestId('outline-open').first()).toHaveAttribute('aria-expanded', 'false');

	// Escape closes it, and the reader is back on the button that opened it.
	await page.keyboard.press('Escape');
	await expect(dialog).toBeHidden();
	await expect(trigger).toBeFocused();
});

test('saves from the dialog, and the page reads the same paper', async ({ page }) => {
	const trigger = await open(page);
	const dialog = page.getByRole('dialog', { name: 'Paper settings' });

	await dialog.getByTestId('outline-open').first().click();
	await dialog.getByLabel('Section 1 title').fill('The Front');
	await expect(dialog.getByTestId('save-hint')).toContainText('1 unsaved change');

	await dialog.getByRole('button', { name: 'Save', exact: true }).click();
	await expect(dialog.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// The same paper, seen by the page: one draft, one save, two containers.
	await page.keyboard.press('Escape');
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByLabel('Section 1 title')).toHaveValue('The Front');
});

test('a link opens the dialog, and closing drops the key from the URL', async ({ page }) => {
	await page.goto('/home?paper-settings=');
	const dialog = page.getByRole('dialog', { name: 'Paper settings' });
	await expect(dialog).toBeVisible();
	await expect(page).toHaveURL(/paper-settings/);

	await page.getByRole('button', { name: 'Close paper settings' }).click();
	await expect(dialog).toBeHidden();
	await expect(page).not.toHaveURL(/paper-settings/);
});
