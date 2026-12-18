import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * Tags: how a paper says which sources print where (TASK-DK0102).
 *
 * A tag is a word on a source. A section prints the sources that carry a tag it
 * names, so the same word on both sides is the whole contract. These cases
 * prove it end to end: set a tag, find a source by it, and route a section by
 * it. The API is `tests/fake-api.mjs`, which stores what is saved.
 */
// The edition page uses the shared fixture paper; the tag flow gets a paper of its own,
// so a parallel spec's reset cannot land between a save and its reload.
const EDITION_PROFILE = '00000000-0000-4000-8000-000000000001';
const PROFILE = '00000000-0000-4000-8000-000000000005';
const SOURCE = '30000000-0000-4000-8000-000000000003';

test.beforeEach(async ({ context, request }) => {
	await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await request.put(`${FAKE_API}/v1/sources/${SOURCE}/tags`, {
		headers: { cookie: 'tdt_session=e2e' },
		data: { tags: [] }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

test('a source card takes tags in one field, beside the label', async ({ page }) => {
	await page.goto(`/sources?settings=${SOURCE}`);
	const card = page.getByRole('form', { name: /Tag test source/ });
	const field = card.getByLabel('Tags');
	await expect(field).toBeVisible();
	// Beside its label on one line, not under it: same row, higher up.
	const label = card.getByText('Tags', { exact: true });
	const labelBox = await label.boundingBox();
	const fieldBox = await field.boundingBox();
	expect(fieldBox && labelBox && Math.abs(fieldBox.y - labelBox.y)).toBeLessThan(12);
	expect(fieldBox!.x).toBeGreaterThan(labelBox!.x);

	await field.fill('Tech, Local');
	await card.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByText('Saved. Takes effect on the next generate.')).toBeVisible();

	// The list shows the tags under the source's name.
	await page.goto('/sources');
	const row = page.locator('.row', { hasText: 'Tag test source' }).first();
	await expect(row.locator('.tag-chip')).toHaveText(['Tech', 'Local']);
});

test('JSON mode shows the tags too, so both views agree', async ({ page }) => {
	await page.goto(`/sources?settings=${SOURCE}`);
	await page.getByRole('button', { name: '{ } JSON' }).click();
	const editor = page.locator('textarea[name="config_json"]');
	// Assert the key is there, not its value: the double is shared with other
	// files that set these same tags, and the case below writes its own.
	await expect(editor).toHaveValue(/"tags": \[/);

	// Edit the tags as JSON and save: one document, one save.
	const document = JSON.parse(await editor.inputValue());
	await editor.fill(JSON.stringify({ ...document, tags: ['Jazz'] }, null, 2));
	await page.getByRole('button', { name: 'Save changes' }).click();
	await expect(page.getByText('Saved. Takes effect on the next generate.')).toBeVisible();

	// Back in the form view, the field the tags came from shows the same word.
	await page.getByRole('button', { name: 'Form' }).click();
	// Scoped to this source's own card: the add panel has a Tags field too, and
	// both live inside a dialog, so a dialog-wide lookup matches two controls.
	const edited = page.getByRole('form', { name: /Tag test source/ });
	await expect(edited.getByLabel('Tags')).toHaveValue('Jazz');
});

test('the source search finds a source by its tag', async ({ page }) => {
	await page.request.put(`${FAKE_API}/v1/sources/${SOURCE}/tags`, {
		headers: { cookie: 'tdt_session=e2e' },
		data: { tags: ['Local'] }
	});
	await page.goto('/sources');
	const search = page.getByLabel('Search your sources');
	await search.fill('local');
	await expect(page.locator('.row', { hasText: 'Tag test source' })).toHaveCount(1);
	await expect(page.locator('.row', { hasText: 'Second test source' })).toHaveCount(0);
});

test('a section prints the sources that carry its tag', async ({ page }) => {
	await page.request.put(`${FAKE_API}/v1/sources/${SOURCE}/tags`, {
		headers: { cookie: 'tdt_session=e2e' },
		data: { tags: ['Tech'] }
	});
	await page.goto(`/papers/${PROFILE}/settings`);

	// The outline opens the selected section's folio.
	await page.getByTestId('section-card').first().getByTestId('outline-open').click();
	const first = page.getByTestId('section-folio').first();
	await first.getByText('Source selection', { exact: true }).click();
	// One field, with the paper's tags offered as you type: a checkbox per tag
	// would not survive a large vocabulary.
	await first.getByLabel('Section 1 tags').fill('Tech');
	const coverage = page.waitForResponse((response) => response.url().includes('/settings/search/coverage') && response.request().method() === 'POST');
	await first.getByLabel('Section 1 tags').press('Enter');
	await expect(page.getByTestId('section-summary').first()).toContainText('tagged “Tech”');
	expect((await (await coverage).json()).sections[0].sources).toBe(1);
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	await page.reload();
	await page.getByTestId('section-folio').first().getByText('Source selection', { exact: true }).click();
	await expect(page.getByRole('button', { name: 'Remove tag Tech from section 1' })).toBeVisible();
});

test('a section that printed nothing says so, and spends no page on it', async ({ page }) => {
	await page.goto(`/papers/${EDITION_PROFILE}/editions/2`);
	await expect(page.getByRole('complementary', { name: 'Quiet sections' })).toContainText(
		'Nothing else in this window.'
	);
});
