import { PREVIEW_URL, FAKE_API } from '../../../tests/ports';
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
const PROFILE = '00000000-0000-4000-8000-00000000000a';

test.beforeEach(async ({ context, request }) => {
	await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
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

test('a section’s folio asks the fuller question', async ({ page }) => {
	// The room a section has is a question about that section, so it is asked
	// from the section's own folio. The tab above the paper is gone: it made four
	// equal truths out of what a reader has two of.
	const modes: string[] = [];
	const answered: string[] = [];
	const sections: (string | null)[] = [];
	await page.route('**/settings/preview', async (route) => {
		const body = route.request().postDataJSON();
		modes.push(body?.mode ?? 'today');
		sections.push(body?.section ?? null);
		const answer = await route.fetch();
		answered.push((await answer.json())?.mode ?? 'none');
		await route.fulfill({ response: answer });
	});
	await page.goto(`/papers/${PROFILE}/settings`);
	// The cache can reuse Today only after its first composition has completed.
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	const folio = page.getByTestId('section-folio').nth(1);
	await page.getByTestId('outline-open').nth(1).click();
	await folio.getByTestId('fill-see').click();
	// The drawing is still there, on the page the section opens: a fuller question
	// is not a failed compose, and it does not empty the panel while it answers.
	await expect(page.getByTestId('drawn-sheet')).toContainText('Latest');
	await expect(page.getByTestId('mode-note')).toHaveAttribute('data-mode', 'fullest');
	// One line, and it says what the view is rather than how it is implemented.
	await expect(page.getByTestId('mode-note')).toContainText('at full size');
	await expect(page.getByTestId('mode-note')).toContainText('unspent sheets stay blank');
	await expect.poll(() => answered).toContain('fullest');
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	expect(modes).toContain('fullest');
	// The answered mode, not the asked one: the browser talks to SvelteKit, which
	// talks to FastAPI, and that second hop used to drop `mode`.
	expect(answered).toContain('fullest');
	// And the question names the section it is about, so the API can leave the
	// rest of the paper printing what it prints (TASK-DK0180).
	expect(sections.at(-1)).toBe('latest');
	// Back to what prints uses the drawing it already has, so nothing is recomposed.
	const before = modes.length;
	await page.getByTestId('mode-back').click();
	await expect(page.getByTestId('mode-note')).toHaveCount(0);
	expect(modes.length).toBe(before);
});
test('the proof follows the section being edited, and asks about it by name', async ({ page }) => {
	// The workspace edits one section at a time, so the drawing frames that
	// section's pages at a readable size. There is no paper-wide scope: a proof is
	// a question about one section, so the whole paper is never the subject
	// (TASK-DK0180).
	await page.goto(`/papers/${PROFILE}/settings`);
	const pager = page.getByRole('group', { name: 'Drawn page' });
	await expect(pager.getByRole('button', { name: 'Show page A1' })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(page.getByTestId('scope-toggle')).toHaveCount(0);
	await page.getByTestId('outline-open').nth(1).click();
	// Latest is not on the front page, so the drawing moved to where the edit is.
	await expect(pager.getByRole('button', { name: 'Show page A1' })).not.toHaveAttribute(
		'aria-pressed',
		'true'
	);
});
test('the fuller view frames the section that asked for it', async ({ page }) => {
	// Opening on the front page would show the one page that already printed. The
	// proof starts on the page the composer gave the section.
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	const pager = page.getByRole('group', { name: 'Drawn page' });
	await expect(pager.getByRole('button', { name: 'Show page A1' })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	const folio = page.getByTestId('section-folio').nth(1);
	await page.getByTestId('outline-open').nth(1).click();
	await folio.getByTestId('fill-see').click();
	// The section under edit is not on the front page, so the proof moved to it.
	await expect(pager.getByRole('button', { name: 'Show page A1' })).not.toHaveAttribute(
		'aria-pressed',
		'true'
	);
});
test('the fuller view draws the allowance a section has not spent', async ({ page }) => {
	// The owner's case: Latest is allowed ten pages and the sources hold three
	// stories. The shape is still part of the layout they are designing, so the
	// room is drawn and the sheets say nothing prints on them (ADR-0047). Today
	// draws none, because today is about what prints.
	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByTestId('outline-open').nth(1).click();
	await page.getByTestId('section-folio').nth(1).getByText('Length and look-back', { exact: true }).click();
	const length = page.locator('input[name="sections.1.pages"]');
	await length.fill('10');
	await length.blur();
	const folio = page.getByTestId('section-folio').nth(1);
	await expect(folio.getByTestId('fill-fact')).toContainText('1 of 10 pages');
	await folio.getByTestId('fill-see').click();
	const spares = page.getByTestId('spare-sheets');
	await expect(spares).toBeVisible();
	await expect(spares.locator('.spare')).toHaveCount(9);
	// The last sheet names the last page of the allowance ("10 of 10").
	await expect(spares.locator('.spare').last()).toContainText('10 of 10');
	await expect(spares).toContainText('Nothing prints on them');
	await page.getByTestId('mode-back').click();
	await expect(page.getByTestId('spare-sheets')).toHaveCount(0);
});
test('the pane offers a reader two questions, not four', async ({ page }) => {
	// What prints next, and what printed. Fullest is asked from the section whose
	// room it draws; sample type is not offered at all, because the sketch it
	// composes is refused by the paper's page ceiling on the very papers that
	// cannot fill their allowance (see the note in `preview.ts`).
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByTestId('drawn-preview')).toHaveAttribute('data-status', /^(ready|slow)$/);
	await expect(page.getByTestId('drawn-sheet')).toContainText('Front Page: lead 1');
	await expect(page.getByTestId('pane-draft')).toBeVisible();
	await expect(page.getByTestId('pane-printed')).toBeVisible();
	await expect(page.getByTestId('pane-fullest')).toHaveCount(0);
	await expect(page.getByTestId('pane-sketch')).toHaveCount(0);
	await expect(page.getByTestId('sketch-empty')).toHaveCount(0);
});
