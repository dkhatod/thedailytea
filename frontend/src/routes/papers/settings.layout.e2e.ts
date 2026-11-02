import { expect, test } from '@playwright/test';

/**
 * Paper settings: the layout editor (ADR-0038; TASK-DK0098). The API is
 * `tests/fake-api.mjs`, which stores what is saved. The validator's rules are
 * proved in `backend/tests/test_layout_service.py`; this file proves the page,
 * the merge and the save path a reader actually uses.
 */
// A paper this file owns, so a parallel spec's reset cannot land mid-save.
const PROFILE = '00000000-0000-4000-8000-000000000004';
const SETTINGS_PROFILE = PROFILE;

test.beforeEach(async ({ context, request }) => {
	// Each case starts from the preset: the double stores what is saved. This
	// reset is scoped to layouts, because the shared one also clears the
	// onboarding job counter that another spec is polling.
	await request.post(`http://localhost:4180/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});

function cards(page: import('@playwright/test').Page) {
	return page.getByTestId('section-card');
}

test('shows the paper as sections and their blocks', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const layout = page.getByRole('region', { name: 'Layout' });
	await expect(layout.getByTestId('section-card')).toHaveCount(2);
	await expect(page.getByLabel('Section 1 title')).toHaveValue('Front Page');
	await expect(page.getByLabel('Section 2 title')).toHaveValue('Latest');
	// The front page is two blocks: a lead and a rail of briefs.
	await expect(page.getByLabel('Lead story items')).toHaveValue('1');
	await expect(page.getByLabel('Brief items')).toHaveValue('4');
});

test('adds a section from the preset and gives the old last one a budget', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Add a section' }).click();
	await expect(cards(page)).toHaveCount(3);

	await page.getByLabel('Section 3 title').fill('The Wire');
	// A single source is the exception; channels are the default, so the list
	// starts folded (TASK-DK0102).
	await page.getByTestId('sources-details').last().locator('summary').click();
	await page.getByRole('checkbox', { name: 'New River Dispatch' }).last().check();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	await page.reload();
	await expect(page.getByLabel('Section 3 title')).toHaveValue('The Wire');
	// "Latest" stopped being last, so its growing budget became a fixed one.
	// The length is a segmented control, so the chosen stop is the checked radio.
	// A collapsed section keeps its controls in the DOM, hidden, so the cards are
	// queried by position rather than by role.
	const sectionCards = page.getByTestId('section-card');
	await expect(sectionCards.nth(1).locator('input[name="sections.1.pages"][value="1"]')).toBeChecked();
	await expect(sectionCards.nth(2).locator('input[name="sections.2.pages"][value="dynamic"]')).toBeChecked();
});

test('reorders sections and saves the new order', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Move Latest up' }).click();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	await page.reload();
	await expect(page.getByLabel('Section 1 title')).toHaveValue('Latest');
	await expect(page.getByLabel('Section 2 title')).toHaveValue('Front Page');
});

test('names the field when the API refuses the save', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByLabel('Section 1 title').fill('taken');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByRole('alert')).toHaveText(
		'Section 1: Pages must be a whole number in range.'
	);
});

test('resets to the preset', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Add a section' }).click();
	await expect(cards(page)).toHaveCount(3);
	await page.getByRole('button', { name: 'Reset to the Front page preset' }).click();
	// It asks once, and names what it will replace.
	await expect(page.getByTestId('reset-dialog')).toContainText(
		'This replaces 3 sections and 4 blocks with the Front page preset.'
	);
	await page.getByRole('button', { name: 'Replace layout' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
	await expect(cards(page)).toHaveCount(2);
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('still saves the choices the reader can make', async ({ page }) => {
		await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
		await page.getByLabel('Section 1 title').fill('The Front');
		await page
			.getByRole('group', { name: 'Section 1 pages' })
			.getByRole('radio', { name: '2', exact: true })
			.check();
		await page.getByRole('button', { name: 'Save' }).click();

		await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
		await expect(page.getByLabel('Section 1 title')).toHaveValue('The Front');
		await expect(
			page.getByRole('group', { name: 'Section 1 pages' }).getByRole('radio', { name: '2', exact: true })
		).toBeChecked();
	});
});

test('a block takes a look and a width, and the paper keeps them', async ({ page, request }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	// The reader shapes a block: a story printed as a list, across half a page.
	await page.getByLabel('Lead story look').selectOption('line');
	await page
		.getByRole('group', { name: 'Lead story width' })
		.getByRole('radio', { name: 'Half' })
		.check();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// A reload shows the choice in the controls, not the old defaults.
	await page.reload();
	await expect(page.getByLabel('Lead story look')).toHaveValue('line');
	await expect(
		page.getByRole('group', { name: 'Lead story width' }).getByRole('radio', { name: 'Half' })
	).toBeChecked();

	// And the choice is what the composer will read on the next edition.
	const stored = await request.get(`http://localhost:4180/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const saved = (await stored.json()).layout.sections[0].blocks[0];
	expect([saved.look, saved.width]).toEqual(['line', 'half']);
});

test('a contents block names later sections, and the paper keeps them (ADR-0045)', async ({
	page,
	request
}) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByLabel('Lead story look').selectOption('contents');

	// The controls exist only for this look, and the count is a pointer count.
	await expect(page.getByTestId('contents-targets')).toBeVisible();
	await expect(page.getByLabel('Contents pointers')).toHaveValue('1');
	await expect(page.getByLabel('Contents look')).toHaveValue('contents');

	// Only sections that print at or after this one can be named: the front
	// page can name itself and Latest.
	await expect(page.getByTestId('contents-targets').getByRole('checkbox')).toHaveCount(2);
	await page.getByRole('checkbox', { name: 'Latest' }).check();
	await page.getByLabel('Contents tags').fill('tech, local');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// A reload shows the targets the reader chose, not the defaults again.
	await page.reload();
	await expect(page.getByLabel('Contents look')).toHaveValue('contents');
	await expect(page.getByRole('checkbox', { name: 'Latest' })).toBeChecked();
	await expect(page.getByLabel('Contents tags')).toHaveValue('tech, local');

	// And the composer reads exactly these keys on the next edition.
	const stored = await request.get(`http://localhost:4180/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const saved = (await stored.json()).layout.sections[0].blocks[0];
	expect(saved.look).toBe('contents');
	expect(saved.from).toEqual(['latest']);
	expect(saved.tags).toEqual(['tech', 'local']);
});

test('the pane shows the draft, then the paper as printed', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);

	// The draft is the default view, and the switch says what each view means.
	await expect(page.getByTestId('pane-draft')).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByText('What the next edition would look like.')).toBeVisible();

	// "As printed" is offered only once the page has composed the saved layout.
	await expect(page.getByRole('group', { name: 'Drawn page' })).toBeVisible();
	await page.getByTestId('pane-printed').click();
	await expect(page.getByTestId('pane-printed')).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByText('The paper as it stands now.')).toBeVisible();

	// Switching back must not lose the draft drawing.
	await page.getByTestId('pane-draft').click();
	await expect(page.getByRole('group', { name: 'Drawn page' })).toBeVisible();
});
