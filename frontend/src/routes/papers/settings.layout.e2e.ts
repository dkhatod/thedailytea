import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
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
	await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

function cards(page: import('@playwright/test').Page) {
	return page.getByTestId('section-card');
}

/** Sections and blocks start folded: open what this case shapes. */
async function openSection(page: import('@playwright/test').Page, at = 0) {
	// The toolbar appears after hydration; URL-selected sections can be open in SSR.
	await expect(page.getByRole('button', { name: 'Delivery' })).toBeVisible();
	const card = page.getByTestId('section-card').nth(at);
	const toggle = card.getByTestId('outline-open');
	// A section the page already opened (a new one) must not be toggled shut.
	if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
	await expect(toggle).toHaveAttribute('aria-expanded', 'true');
	const folio = page.getByTestId('section-folio').nth(at);
	for (const group of await folio.locator('details.folio-group').all()) {
		if (!(await group.evaluate((el: HTMLDetailsElement) => el.open))) await group.locator(':scope > summary').click();
	}
	return folio;
}

async function openBlock(card: import('@playwright/test').Locator, at = 0) {
	const toggle = card.getByTestId('block-open').nth(at);
	if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
	await expect(toggle).toHaveAttribute('aria-expanded', 'true');
}

/**
 * The look, width and size are the block's own disclosure (ADR-0076): opening a
 * block says what it prints at, and the pickers unfold under "Look, width and
 * size". The tiles are not in the page until it opens, so every case that
 * chooses one opens it here, as a reader does.
 */
async function openLookAndWidth(card: import('@playwright/test').Locator) {
	// One block per section is open: the one whose controls the reader asked for.
	const disclosure = card.locator('.block-body[data-open="true"]').getByTestId('block-geometry');
	await expect(disclosure).toBeVisible();
	if ((await disclosure.getAttribute('aria-expanded')) !== 'true') await disclosure.click();
	await expect(disclosure).toHaveAttribute('aria-expanded', 'true');
}


test('shows the paper as sections and their blocks', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const layout = page.getByRole('region', { name: 'Sections' });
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
	await openSection(page, 2);

	await page.getByLabel('Section 3 title').fill('The Wire');
	// Pin a source through the bounded search.
	const sources = page.getByRole('combobox', { name: 'Search sources for section 3' });
	await sources.fill('New River');
	await page.getByRole('option', { name: 'New River Dispatch' }).click();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	await page.reload();
	await expect(page.getByLabel('Section 3 title')).toHaveValue('The Wire');
	// "Latest" stopped being last, so its growing budget became a fixed one. The
	// length is a box: a number, or empty for "as long as it needs". A folded
	// section keeps its controls in the DOM, so the cards are queried by position.
	const sectionFolios = page.getByTestId('section-folio');
	await expect(sectionFolios.nth(1).locator('input[name="sections.1.pages"]')).toHaveValue('1');
	await expect(sectionFolios.nth(2).locator('input[name="sections.2.pages"]')).toHaveValue('');
});

test('reorders sections and saves the new order', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await page.getByRole('button', { name: 'Section actions for Latest' }).click();
	await page.getByRole('button', { name: 'Move Latest up' }).click();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	await page.reload();
	await expect(page.getByLabel('Section 1 title')).toHaveValue('Latest');
	await expect(page.getByLabel('Section 2 title')).toHaveValue('Front Page');
});

test('names the field when the API refuses the save', async ({ page }) => {
	await page.goto(`/papers/${SETTINGS_PROFILE}/settings`);
	await openSection(page);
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
	await page.getByTestId('page-open').click();
	await page.getByRole('button', { name: 'Restore default layout…' }).click();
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
		await page.locator('.quantity-group').first().locator('summary').click();
		await page.getByLabel('Section 1 title').fill('The Front');
		await page.getByLabel('Section 1 max length in pages').fill('2');
		await page.getByRole('button', { name: 'Save' }).click();

		await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
		await expect(page.getByLabel('Section 1 title')).toHaveValue('The Front');
		await expect(page.getByLabel('Section 1 max length in pages')).toHaveValue('2');
	});
});

test('a block takes a look and a width, and the paper keeps them', async ({ page, request }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	// The reader shapes a block: a story printed as a list, across half a page.
	const front = await openSection(page);
	await openBlock(front);
	await openLookAndWidth(front);
	await page.getByRole('radio', { name: 'Lead story: Headlines' }).check();
	await page
		.getByRole('group', { name: 'Lead story width' })
		.getByRole('radio', { name: 'Half' })
		.check();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// A reload shows the choice in the controls, not the old defaults.
	await page.reload();
	const again = await openSection(page);
	await openBlock(again);
	await openLookAndWidth(again);
	await expect(page.getByRole('radio', { name: 'Lead story: Headlines' })).toBeChecked();
	await expect(
		page.getByRole('group', { name: 'Lead story width' }).getByRole('radio', { name: 'Half' })
	).toBeChecked();

	// And the choice is what the composer will read on the next edition.
	const stored = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const saved = (await stored.json()).layout.sections[0].blocks[0];
	expect([saved.look, saved.width]).toEqual(['line', 'half']);
});

test('a section takes an order and a quiet line, and the paper keeps them', async ({
	page,
	request
}) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	await openSection(page);
	// Two settings the composer already honoured and the surface could not
	// reach (TASK-DK0177): how the section ranks, and what it says on a quiet day.
	await page
		.getByRole('group', { name: 'Section 1 story order' })
		.getByRole('radio', { name: 'Starting soonest' })
		.check();
	await page.getByLabel('Section 1 sentence for a quiet day').fill('Nothing announced today.');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// The controls keep it after a reload, and the composer will read it.
	await page.reload();
	await openSection(page);
	await expect(
		page.getByRole('group', { name: 'Section 1 story order' }).getByRole('radio', { name: 'Starting soonest' })
	).toBeChecked();
	await expect(page.getByLabel('Section 1 sentence for a quiet day')).toHaveValue(
		'Nothing announced today.'
	);
	const stored = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const saved = (await stored.json()).layout.sections[0];
	expect([saved.rank, saved.empty]).toEqual(['soonest_first', 'Nothing announced today.']);
});

test('the width and size menus draw the page, and say the hint in text (TASK-DK0105)', async ({
	page
}) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const front = await openSection(page);
	await openBlock(front);
	await openLookAndWidth(front);

	// The width menu is a drawing: Narrow inks four of the page's twelve columns.
	const width = page.getByRole('group', { name: 'Lead story width' });
	await width.getByRole('radio', { name: 'Narrow' }).check();
	await expect(width.getByTestId('span-hint')).toHaveText('Four columns: a rail beside a story.');

	// No hint hides in a `title`: touch and the keyboard cannot reach one.
	await expect(front.locator('[title]')).toHaveCount(0);
	// The look menu says its chosen sentence under the tiles, not above them.
	await expect(
		page.getByRole('group', { name: 'Lead story look' }).getByTestId('look-hint')
	).not.toBeEmpty();

	// The choice is what the form posts, so the API stores it.
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');
});

test('sources say which ones your tags already reach (TASK-DK0107)', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const front = await openSection(page);
	// One source carries `substack`; with the tag set, the section reaches it.
	await page.getByLabel('Section 1 tags').fill('substack');
	await page.getByLabel('Section 1 tags').press('Enter');
	const search = front.getByRole('combobox', { name: /Search sources/ });
	await search.fill('Long Margin');
	const reached = front.getByRole('option', { name: /The Long Margin/ });
	await expect(reached).toContainText('#substack');
	await search.fill('New River');
	await expect(front.getByRole('option', { name: 'New River Dispatch' })).toBeVisible();
});

test('a contents block names later sections, and the paper keeps them (ADR-0045)', async ({
	page,
	request
}) => {
	await page.goto(`/papers/${PROFILE}/settings`);
	const front = await openSection(page);
	await openBlock(front);
	await openLookAndWidth(front);
	await page.getByRole('radio', { name: 'Lead story: Contents' }).check();

	// The controls exist only for this look, and the count is a pointer count.
	await expect(page.getByTestId('contents-targets')).toBeVisible();
	await expect(page.getByLabel('Contents pointers')).toHaveValue('1');
	await expect(page.getByRole('radio', { name: 'Contents: Contents' })).toBeChecked();

	// Only sections that print at or after this one can be named: the front
	// page can name itself and Latest.
	await expect(page.getByTestId('contents-targets').getByRole('checkbox')).toHaveCount(2);
	await page.getByRole('checkbox', { name: 'Latest' }).check();
	await page.getByLabel('Contents tags').fill('tech, local');
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved · applies to the edition');

	// A reload shows the targets the reader chose, not the defaults again.
	await page.reload();
	const reopened = await openSection(page);
	await openBlock(reopened);
	await openLookAndWidth(reopened);
	await expect(page.getByRole('radio', { name: 'Contents: Contents' })).toBeChecked();
	await expect(page.getByRole('checkbox', { name: 'Latest' })).toBeChecked();
	await expect(page.getByLabel('Contents tags')).toHaveValue('tech, local');

	// And the composer reads exactly these keys on the next edition.
	const stored = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/layout`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const saved = (await stored.json()).layout.sections[0].blocks[0];
	expect(saved.look).toBe('contents');
	expect(saved.from).toEqual(['latest']);
	expect(saved.tags).toEqual(['tech', 'local']);
});

test('the pane shows today and the paper as printed', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/settings`);

	// Today is the default view, and the switch says what each view means. The
	// fuller question belongs to a section's folio, not to this switch.
	await expect(page.getByTestId('pane-draft')).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByText('What the next edition would print.')).toBeVisible();

	// "As printed" is offered only once the page has composed the saved layout.
	await expect(page.getByRole('group', { name: 'Drawn page' })).toBeVisible();
	await page.getByTestId('pane-printed').click();
	await expect(page.getByTestId('pane-printed')).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByText('The paper as it stands now.')).toBeVisible();

	// Switching back must not lose the draft drawing.
	await page.getByTestId('pane-draft').click();
	await expect(page.getByRole('group', { name: 'Drawn page' })).toBeVisible();
});


test('a section can be given another block', async ({ page }) => {
	// The group that holds the look controls used to render only when a block
	// already existed, so a section with none had no way to get one: nothing could
	// print in it and nothing could be shaped. The group is always there now, and
	// the block a reader adds arrives open, because the next act is to give it a
	// look and a cap.
	await page.goto(`/papers/${PROFILE}/settings`);
	await openSection(page, 1);
	const folio = page.getByTestId('section-folio').nth(1);
	const before = await folio.getByTestId('block-open').count();
	await folio.getByTestId('block-add').click();
	await expect(folio.getByTestId('block-open')).toHaveCount(before + 1);
	const added = folio.getByTestId('block-open').last();
	await expect(added).toHaveAttribute('aria-expanded', 'true');
	// The new block carries its own look, so it is shippable as it stands.
	await expect(added).toContainText('of');
	await expect(folio.locator('input[type=hidden][name$=".blocks.' + before + '.key"]')).toHaveCount(1);
});
