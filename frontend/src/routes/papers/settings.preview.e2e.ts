import { expect, test } from '@playwright/test';

/**
 * The two questions the settings preview answers (ADR-0047, TASK-DK0123).
 *
 * The preview is a real compose, so it can only promise what the next edition
 * will print. That is the *Today* tab and it stays honest. *Fullest* asks the
 * other question — what does this section look like when it is full — with the
 * window and the seen items switched off.
 *
 * `tests/fake-api.mjs` is the double; it cannot compose, so these cases prove the
 * request, the answer and the sentence, not the solver
 * (`backend/tests/test_edition_preview.py` owns that).
 */
const PROFILE = '00000000-0000-4000-8000-000000000007';

test.beforeEach(async ({ context, request }) => {
	await request.post(`http://localhost:4180/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
});

test('zoomed paper pans by dragging and Fit restores the page', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	const proof = page.getByTestId('drawn-sheet');
	for (let i = 0; i < 8; i++) await page.getByRole('button', { name: 'Zoom in' }).click();
	const box = await proof.boundingBox();
	await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
	await page.mouse.down();
	await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2 - 100, { steps: 5 });
	await page.mouse.up();
	await expect.poll(() => proof.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
	await page.getByRole('button', { name: 'Fit page' }).click();
	await expect(page.getByRole('button', { name: 'Fit page' })).toHaveAttribute('aria-pressed', 'true');
});

test('the pane opens on Today', async ({ page }) => {
	const modes: string[] = [];
	await page.route('**/settings/preview', async (route) => {
		const body = route.request().postDataJSON();
		modes.push(body?.mode ?? 'today');
		await route.continue();
	});

	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('pane-draft')).toHaveAttribute('aria-pressed', 'true');
	expect(modes.every((mode) => mode === 'today')).toBe(true);
});

test('Fullest asks for the other question', async ({ page }) => {
	const modes: string[] = [];
	const answered: string[] = [];
	await page.route('**/settings/preview', async (route) => {
		const body = route.request().postDataJSON();
		modes.push(body?.mode ?? 'today');
		const answer = await route.fetch();
		answered.push((await answer.json())?.mode ?? 'none');
		await route.fulfill({ response: answer });
	});

	await page.goto(`/papers/${PROFILE}/settings`);
	// The cache can reuse Today only after its first composition has completed.
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);

	await page.getByTestId('pane-fullest').click();
	await expect(page.getByTestId('pane-fullest')).toHaveAttribute('aria-pressed', 'true');
	// The drawing is still there: a fuller question is not a failed compose.
	await expect(page.getByTestId('drawn-sheet')).toContainText('Front Page: lead 1');
	await expect.poll(() => answered).toContain('fullest');
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	expect(modes).toContain('fullest');
	// The answered mode, not the asked one: the browser talks to SvelteKit, which
	// talks to FastAPI, and that second hop used to drop `mode`.
	expect(answered).toContain('fullest');

	// Back to Today uses the drawing it already has, so nothing is recomposed.
	const before = modes.length;
	await page.getByTestId('pane-draft').click();
	expect(modes.length).toBe(before);
});

test('Fullest draws the allowance a section has not spent', async ({ page }) => {
	// The owner's case: Latest is allowed ten pages and the sources hold three
	// stories. The shape is still part of the layout they are designing, so
	// Fullest draws the nine unspent sheets and says nothing prints on them
	// (ADR-0047). Today draws none, because today is about what prints.
	await page.goto(`/papers/${PROFILE}/settings`);

	await page.getByTestId('outline-open').nth(1).click();
	await page.getByTestId('section-folio').nth(1).getByText('Length and look-back', { exact: true }).click();
	const length = page.locator('input[name="sections.1.pages"]');
	await length.fill('10');
	await length.blur();

	await page.getByTestId('pane-fullest').click();
	const spares = page.getByTestId('spare-sheets');
	await expect(spares).toBeVisible();
	await expect(spares.locator('.spare')).toHaveCount(9);
	// The last sheet names the last page of the allowance ("10 of 10").
	await expect(spares.locator('.spare').last()).toContainText('10 of 10');
	await expect(spares).toContainText('Nothing prints on them');

	await page.getByTestId('pane-draft').click();
	await expect(page.getByTestId('spare-sheets')).toHaveCount(0);
});

test('Sketch fills an allowance the sources cannot fill', async ({ page }) => {
	// A reader with three stories and ten pages of allowance cannot judge the
	// shape from a one-page drawing. Sketch composes the allowance with sample
	// type, so the paper can be read at the size it would print.
	const modes: string[] = [];
	const answered: string[] = [];
	await page.route('**/settings/preview', async (route) => {
		const body = route.request().postDataJSON();
		modes.push(body?.mode ?? 'today');
		const answer = await route.fetch();
		answered.push((await answer.json())?.mode ?? 'none');
		await route.fulfill({ response: answer });
	});

	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByTestId('outline-open').nth(1).click();
	await page.getByTestId('section-folio').nth(1).getByText('Length and look-back', { exact: true }).click();
	const length = page.locator('input[name="sections.1.pages"]');
	await length.fill('10');
	await length.blur();

	await page.getByTestId('pane-sketch').click();
	await expect(page.getByTestId('pane-sketch')).toHaveAttribute('aria-pressed', 'true');
	expect(modes).toContain('sketch');

	// Ten pages of Latest, after the front page: the pane pages through every
	// sheet, not only the one the sources could fill.
	await expect(page.locator('.pages button')).toHaveCount(11);
	// And no spare strip: the sketch spent the allowance instead of reserving it.
	await expect(page.getByTestId('spare-sheets')).toHaveCount(0);
	// The sample carries no prose. Placeholder rules stand in for the body, at the
	// rows the composer measured, so the shape is honest without invented words.
	await expect(page.getByTestId('sketch-lines').first()).toBeVisible();
	// The server answered the question that was asked. `mode` used to die on the
	// SvelteKit hop, so the pane relabelled itself and asked the same question.
	expect(answered).toContain('sketch');
});
