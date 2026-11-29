import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * Paper settings says what it will print (TASK-DK0106).
 *
 * The page used to name the schema: "Look back", "Allow older stories",
 * "Kinds". A reader had to know the composer to guess the outcome. These
 * assertions read the outcome instead, from the page a reader gets — and none
 * of them opens a control, because the sentence is the point.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

test('gives each section one sentence about what it prints', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const first = page.getByTestId('section-summary').first();
	await expect(first).toHaveText(
		/^Prints (all \d+ sources|\d+ source) from the last 7 days\. Up to 1 page, in 2 blocks\.$/
	);
	// The last section may grow with its items, and says so.
	await expect(page.getByTestId('section-summary').last()).toContainText(
		'from the last 7 days.'
	);
});

test('says the archive rule it switches, and the bound it can prove', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const rule = page.getByTestId('archive-rule').first();
	await expect(rule).toContainText('older than the last 7 days that has never printed');
	// The count comes from the block's own cap: 1 item for the lead.
	await expect(rule).toContainText('1 more item can come from it');
	// The controls live in a folded block, so the box is found by its field.
	await expect(page.locator('input[name$=".allow_archive"]').first()).not.toBeChecked();

	// The brief block caps at four, so the sentence changes with it.
	await expect(page.getByTestId('archive-rule').nth(1)).toContainText(
		'Up to 4 more items can come from it'
	);
});

test('names no control after a schema field', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const names = await page
		.locator('input:not([type=hidden]), select, textarea')
		.evaluateAll((controls) =>
			controls
				.filter((control) => (control as HTMLInputElement).type !== 'hidden')
				.map(
					(control) =>
						control.getAttribute('aria-label') ??
						control.closest('label')?.textContent?.trim() ??
						''
				)
		);
	const bare = names.filter((name) =>
		/^(pages|window|look|width|max|types|aliases|allow_archive|rank|cap)$/i.test(name)
	);
	expect(bare).toEqual([]);
	// Every control is named, so a screen reader never reads "combobox".
	expect(names.filter((name) => name === '')).toEqual([]);
});

test('keeps the tag control concise without the old explanatory blurb', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByTestId('section-folio').first().getByText('Source selection', { exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Section 1 tags' })).toBeVisible();
	await expect(page.getByText('Separate tags with commas. Leave blank to match all sources.')).toHaveCount(0);
});
