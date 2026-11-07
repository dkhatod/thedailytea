import { expect, test } from '@playwright/test';

/**
 * One save, a dirty state, a Discard and a confirmed Reset (TASK-DK0108).
 *
 * The page keeps one draft and one saved copy, and compares them. These cases
 * prove what a reader relies on: a change is announced, a refresh warns, a
 * Discard returns to the printed paper, and a Reset cannot wipe a layout by
 * accident.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
// A profile no other spec saves to: a save and its assertions are one step, and
// a parallel file's reset must not land between them.
const SETTINGS_PROFILE = '00000000-0000-4000-8000-000000000003';

// This spec owns SETTINGS_PROFILE, so it resets only that paper: an unscoped
// reset would land in another file's test while it runs in parallel.
test.beforeAll(async ({ request }) => {
	await request.post(
		`http://localhost:4180/__layout-reset?profile=${SETTINGS_PROFILE}`,
		{ headers: { cookie: 'tdt_session=e2e' } }
	);
});

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});


/** Sections and blocks start folded: open what this case shapes. */
async function openSection(page: import('@playwright/test').Page, at = 0) {
	const card = page.getByTestId('section-card').nth(at);
	const toggle = card.getByTestId('outline-open');
	// A section the page already opened (a new one) must not be toggled shut.
	if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
	await expect(toggle).toHaveAttribute('aria-expanded', 'true');
	const group = page.getByTestId('section-folio').nth(at).locator('.quantity-group');
	if (!(await group.evaluate((el: HTMLDetailsElement) => el.open))) await group.locator('summary').click();
	return card;
}

test('says it is saved, and what a save will affect', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const actions = page.getByTestId('save-actions');
	// The date is the API's next compose time, not this page's business.
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition on');
	// Nothing to discard or undo on a clean page.
	await expect(actions.getByRole('button', { name: /^Discard/ })).toHaveCount(0);
});

test('counts the unsaved changes and names them', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await openSection(page);
	await page.getByLabel('Section 1 title').fill('The Front');
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');

	// A schedule change is one more.
	await page.getByRole('button', { name: 'Delivery' }).click();
	await page.locator('label.day-pick', { hasText: 'Sat' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('2 unsaved changes');
});

test('discards back to the printed paper', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await openSection(page);
	await page.getByLabel('Section 1 title').fill('The Front');
	await page.getByRole('button', { name: /^Discard/ }).click();
	await expect(page.getByLabel('Section 1 title')).toHaveValue('Front Page');
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
});

test('saves the schedule and the layout in one submit', async ({ page, request }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await openSection(page);
	await page.getByLabel('Section 1 title').fill('The Front');
	await page.getByRole('button', { name: 'Delivery' }).click();
	await page.getByLabel('Press runs at').fill('09:30');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// Both halves reached the API.
	const layout = await request.get(`http://localhost:4180/v1/profiles/${SETTINGS_PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect((await layout.json()).layout.sections[0].title).toBe('The Front');
	const schedule = await request.get(
		`http://localhost:4180/v1/profiles/${SETTINGS_PROFILE}/schedule`,
		{ headers: { cookie: 'tdt_session=e2e' } }
	);
	expect((await schedule.json()).time).toBe('09:30');
});

test('warns before a refresh throws the draft away', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);

	// The browser asks its own question when `beforeunload` is cancelled. Ask
	// the page directly, so the answer is the handler's, not a browser prompt.
	const asked = () =>
		page.evaluate(() => {
			const event = new Event('beforeunload', { cancelable: true });
			window.dispatchEvent(event);
			return event.defaultPrevented;
		});

	expect(await asked()).toBe(false);
	await openSection(page);
	await page.getByLabel('Section 1 title').fill('The Front');
	expect(await asked()).toBe(true);

	// And it stops asking once the draft is gone.
	await page.getByRole('button', { name: /^Discard/ }).click();
	expect(await asked()).toBe(false);
});

test('asks once before replacing the layout, and cancelling changes nothing', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Add a section' }).click();
	await openSection(page, 2);
	await page.getByTestId('section-folio').nth(2).getByRole('textbox').first().fill('The Wire');

	await page.getByTestId('page-settings').locator('summary').click();
	await page.getByRole('button', { name: 'Restore default layout…' }).click();
	await expect(page.getByTestId('reset-dialog')).toBeVisible();
	await expect(page.getByTestId('reset-dialog')).toContainText(
		'This replaces 3 sections and 4 blocks with the Front page preset.'
	);
	await page.getByRole('button', { name: 'Keep my layout' }).click();

	await expect(page.getByTestId('section-card')).toHaveCount(3);
	await openSection(page, 2);
	await expect(page.getByTestId('section-folio').nth(2).getByRole('textbox').first()).toHaveValue(
		'The Wire'
	);
	await expect(page.getByTestId('save-hint')).toContainText('unsaved');
});

test('replaces the layout from the dialog, and leaves the schedule alone', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Delivery' }).click();
	await page.locator('label.day-pick', { hasText: 'Sat' }).click();
	await page.getByRole('button', { name: 'Delivery' }).click();
	await page.getByRole('button', { name: 'Add a section' }).click();
	await page.getByTestId('page-settings').locator('summary').click();
	await page.getByRole('button', { name: 'Restore default layout…' }).click();
	await page.getByRole('button', { name: 'Replace layout' }).click();

	await expect(page.getByTestId('section-card')).toHaveCount(2);
	// The schedule edit was never saved, so a reset of the layout keeps it.
	await page.getByRole('button', { name: 'Delivery' }).click();
	await expect(page.getByRole('checkbox', { name: 'Sat' })).toBeChecked();
});

test('a refused layout keeps the draft and names the field', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await openSection(page);
	await page.getByLabel('Section 1 title').fill('taken');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('alert')).toHaveText(
		'Section 1: Pages must be a whole number in range.'
	);
	// The reader's edit is still there to correct.
	await expect(page.getByLabel('Section 1 title')).toHaveValue('taken');
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('saves both the schedule and the layout from one button', async ({ page, request }) => {
		// No scripting, so every section's controls are already open.
		await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
		await page.locator('.quantity-group').first().locator('summary').click();
		await page.getByLabel('Section 1 title').fill('The Front');
		await page.getByLabel('Press runs at').fill('09:30');
		await page.getByRole('button', { name: 'Save' }).click();
		await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

		// The POST redirects to a re-render, which can arrive before the action's
		// own read settles. Ask the API what was stored instead of reading the
		// sentence one response happened to draw.
		const headers = { cookie: 'tdt_session=e2e' };
		const schedule = await request.get(
			`http://localhost:4180/v1/profiles/${SETTINGS_PROFILE}/schedule`,
			{ headers }
		);
		expect((await schedule.json()).time).toBe('09:30');
		const layout = await request.get(
			`http://localhost:4180/v1/profiles/${SETTINGS_PROFILE}/layout`,
			{ headers }
		);
		expect((await layout.json()).layout.sections[0].title).toBe('The Front');

		// And a fresh read of that paper draws both, from one save.
		await page.reload();
		await expect(page.getByLabel('Section 1 title')).toHaveValue('The Front');
		await expect(page.getByLabel('Press runs at')).toHaveValue('09:30');
		await expect(page.getByText(/Weekdays · 09:30 · America\/New_York/)).toHaveCount(0);
	});
});
