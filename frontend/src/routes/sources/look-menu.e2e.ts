import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

/**
 * The source card's look shortcut (design §12; TASK-DK0094).
 *
 * A source card says where the source prints and lets the reader choose that
 * block's look. The look is stored in the block, so this is the one writer: the
 * settings page's own menu edits the same key.
 *
 * The API is `tests/fake-api.mjs`, which stores what is saved.
 */
const SOURCE = '30000000-0000-4000-8000-000000000001';
const PROFILE = '00000000-0000-4000-8000-000000000001';

async function open(page: Page) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto(`/sources?settings=${encodeURIComponent(SOURCE)}`);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await expect.poll(() => dialog.evaluate((node) => node.matches(':modal'))).toBe(true);
	return dialog;
}

test.beforeEach(async ({ request }) => {
	// The double remembers a saved layout, so each case starts from the preset.
	await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
});

test('says where a source prints and changes that block’s look', async ({ page, request }) => {
	const dialog = await open(page);
	const menu = dialog.getByLabel('How Latest prints Settings test source');
	await expect(dialog.getByText('Appears in')).toBeVisible();
	await expect(menu).toBeVisible();

	// The menu starts on Automatic: the block stores no look until the reader
	// chooses one.
	await expect(menu).toHaveValue('auto');
	await menu.selectOption('line');
	await dialog.locator('section.appears form button').click();

	await expect(dialog.locator('section.appears').getByRole('status')).toContainText(
		'Latest now prints Settings test source as Headlines'
	);
	// The card stays open, and shows the saved value rather than the draft.
	await expect(dialog.getByLabel('How Latest prints Settings test source')).toHaveValue('line');

	const stored = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const block = (await stored.json()).layout.sections[1].blocks[0];
	expect(block.look).toBe('line');
});

test('works without JavaScript', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto(`/sources?settings=${encodeURIComponent(SOURCE)}`);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	const menu = dialog.getByLabel('How Latest prints Settings test source');
	await menu.selectOption('line');
	await dialog.locator('section.appears form button').click();

	await expect(page.getByText('now prints').first()).toBeVisible();
});
