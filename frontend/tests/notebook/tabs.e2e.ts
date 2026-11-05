import { expect, test } from '@playwright/test';
import { FAKE_API, arrangementTabs, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('the tab strip creates an untitled note', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await tabs.getByRole('button', { name: 'New note', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Untitled note');
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Untitled note');
});

test('arrangement drag moves an inactive tab without switching writing', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	const editor = page.getByLabel('Markdown note');
	await editor.evaluate((element) => { (window as any).__arrangementEditor = element; (window as any).__arrangementActivations = []; new MutationObserver(() => { const selected = document.querySelector('.note-tabs [aria-selected="true"]'); (window as any).__arrangementActivations.push(selected?.textContent); }).observe(document.querySelector('.note-tabs')!, { attributes: true, attributeFilter: ['aria-selected'], subtree: true }); });
	const writes: string[] = [];
	page.on('request', (req) => { if (['POST', 'PATCH', 'PUT', 'DELETE'].includes(req.method()) && req.url().includes('/api/')) writes.push(req.url()); });
	await tabs.getByRole('tab', { name: 'Third tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Second tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await expect(editor).toHaveText('Second tab writing.');
	expect(await editor.evaluate((element) => element === (window as any).__arrangementEditor)).toBe(true);
	expect(await page.evaluate(() => (window as any).__arrangementActivations)).toEqual([]);
	expect(writes).toEqual([]);
});

test('arrangement keyboard moves a focused tab without switching writing', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const focused = tabs.getByRole('tab', { name: 'Second tab', exact: true });
	await focused.focus();
	await focused.press('Alt+Shift+ArrowLeft');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab', 'First tab']);
	await expect(focused).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await expect(page.getByRole('status').filter({ hasText: 'Second tab moved to position 2 of 3' })).toHaveCount(1);
	await focused.press('Alt+Shift+ArrowLeft');
	await focused.press('Alt+Shift+ArrowLeft');
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab', 'First tab']);
	await tabs.getByRole('button', { name: 'Close Third tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'First tab']);
	await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
		await page.getByRole('button', { name: 'Delete note', exact: true }).click();
	await expect(tabs.getByRole('tab', { name: 'Second tab', exact: true })).toHaveCount(0);
});

test('arrangement cancel restores the original order during a real drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const source = await tabs.getByRole('tab', { name: 'Third tab', exact: true }).boundingBox();
	const target = await tabs.getByRole('tab', { name: 'Second tab', exact: true }).boundingBox();
	await page.mouse.move(source!.x + source!.width / 2, source!.y + source!.height / 2);
	await page.mouse.down();
	await page.mouse.move(target!.x + target!.width / 2, target!.y + target!.height / 2, { steps: 10 });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await page.keyboard.press('Escape');
	await page.mouse.up();
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
});

test('arrangement cancel reconciles a tab closed during a drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const source = tabs.getByRole('tab', { name: 'Third tab', exact: true }).locator('..');
	const target = tabs.getByRole('tab', { name: 'Second tab', exact: true }).locator('..');
	const payload = await page.evaluateHandle(() => new DataTransfer());
	await source.dispatchEvent('dragstart', { dataTransfer: payload });
	await target.dispatchEvent('dragover', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await tabs.getByRole('button', { name: 'Close First tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab']);
	await source.dispatchEvent('dragend', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
});

test('arrangement active drag keeps editor identity and undo', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added');
	await expect(editor).toHaveText('Second tab writing. Added');
	await page.keyboard.press('Shift+ArrowLeft');
	await page.keyboard.press('Shift+ArrowLeft');
	await editor.evaluate((element) => { const selection = window.getSelection()!; (window as any).__activeArrangementEditor = element; (window as any).__arrangementSelection = { anchor: selection.anchorOffset, focus: selection.focusOffset, text: selection.toString() }; });
	await tabs.getByRole('tab', { name: 'Second tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Third tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab', 'First tab']);
	expect(await editor.evaluate((element) => element === (window as any).__activeArrangementEditor)).toBe(true);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await editor.focus();
	expect(await editor.evaluate(() => { const selection = window.getSelection()!; return { anchor: selection.anchorOffset, focus: selection.focusOffset, text: selection.toString() }; })).toEqual(await page.evaluate(() => (window as any).__arrangementSelection));
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).toHaveText('Second tab writing.');
	await page.getByRole('button', { name: 'Back', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('First tab');
});

test('arrangement QA outside drop restores state and permits a subsequent drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.evaluate(element => { (window as any).__qaEditor = element; });
	const source = (await tabs.getByRole('tab', { name: 'Third tab', exact: true }).boundingBox())!;
	const target = (await tabs.getByRole('tab', { name: 'Second tab', exact: true }).boundingBox())!;
	await page.mouse.move(source.x + source.width / 2, source.y + source.height / 2);
	await page.mouse.down();
	await page.mouse.move(target.x + target.width / 2, target.y + target.height / 2, { steps: 10 });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await page.mouse.move(10, 10, { steps: 10 });
	await page.mouse.up();
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
	await expect(editor).toHaveText('Second tab writing.');
	expect(await editor.evaluate(element => element === (window as any).__qaEditor)).toBe(true);
	await tabs.getByRole('tab', { name: 'Third tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Second tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
});

test('arrangement QA rejects synthetic external payload', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const payload = await page.evaluateHandle(() => { const data = new DataTransfer(); data.setData('text/plain', 'Third tab'); return data; });
	const target = tabs.getByRole('tab', { name: 'Second tab', exact: true });
	await target.dispatchEvent('dragenter', { dataTransfer: payload });
	await target.dispatchEvent('dragover', { dataTransfer: payload });
	await target.dispatchEvent('drop', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
	await expect(page.getByLabel('Markdown note')).toHaveText('Second tab writing.');
});

test('arrangement QA keeps an unfinished source comment in its writing note', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Third note', exact: true }).click();
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	await tabs.getByRole('tab', { name: 'Working note', exact: true }).click();
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	const comment = source.getByLabel('Comment', { exact: true });
	await comment.fill('Unfinished thought for this note.');
	await tabs.getByRole('tab', { name: 'Field note', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Third note', exact: true }));
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Working note');
	await expect(source).toContainText('Original saved wording.');
	await expect(comment).toHaveValue('Unfinished thought for this note.');
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
});

test('arrangement QA geometry after arranging', async ({ page, baseURL, request }, testInfo) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await page.getByLabel('Note title').fill('A deliberately long title for the arranged notebook tab that must be truncated');
	await page.getByLabel('Note title').press('Enter');
	const longTitle = tabs.getByRole('tab', { name: /^A deliberately long title/ });
	for (const width of [1440, 390]) {
		await page.setViewportSize({ width, height: 844 });
		if (width === 390) {
			const closeMargin = page.getByRole('button', { name: 'Close reference margin', exact: true });
			if (await closeMargin.isVisible()) await closeMargin.click();
			const closeLibrary = page.getByRole('button', { name: 'Collapse notes library', exact: true });
			if (await closeLibrary.isVisible()) await closeLibrary.click();
		}
		await expect(page.locator('.writing-panel')).not.toHaveAttribute('inert', '');
		await longTitle.scrollIntoViewIfNeeded();
		await longTitle.click();
		await expect(longTitle).toBeFocused();
		await longTitle.press(width === 1440 ? 'Alt+Shift+ArrowLeft' : 'Alt+Shift+ArrowRight');
		await expect(longTitle).toBeFocused();
		await expect(tabs.getByRole('tab')).toHaveText(width === 1440
			? ['Third tab', 'A deliberately long title for the arranged notebook tab that must be truncated', 'First tab']
			: ['Third tab', 'First tab', 'A deliberately long title for the arranged notebook tab that must be truncated']);
		await longTitle.scrollIntoViewIfNeeded();
		const close = tabs.getByRole('button', { name: /^Close A deliberately long title/ });
		await close.scrollIntoViewIfNeeded();
		await expect(close).toBeVisible();
		await close.click({ trial: true });
		await expect(page.locator('.writing-footer [role="status"]')).toHaveText('Saved');
		const metrics = await tabs.evaluate(element => {
			const title = Array.from(element.querySelectorAll('[role="tab"]')).find(el => el.textContent?.startsWith('A deliberately long title'))!;
			const rect = element.getBoundingClientRect();
			const label = title.querySelector('span')!;
			const style = getComputedStyle(label);
			const close = title.parentElement!.querySelector('button[aria-label^="Close"]')!;
			return { viewport: innerWidth, document: document.documentElement.scrollWidth, strip: { width: rect.width, scrollWidth: element.scrollWidth }, title: { width: label.clientWidth, scrollWidth: label.scrollWidth, overflow: style.overflow, textOverflow: style.textOverflow }, close: { width: close.getBoundingClientRect().width, height: close.getBoundingClientRect().height } };
		});
		console.log(`arrangement geometry ${testInfo.project.name || 'browser'} ${JSON.stringify(metrics)}`);
		expect(metrics.document).toBeLessThanOrEqual(width);
		expect(metrics.title.textOverflow).toBe('ellipsis');
		expect(metrics.title.scrollWidth).toBeGreaterThan(metrics.title.width);
		expect(metrics.close.width).toBeGreaterThan(0);
		expect(metrics.close.height).toBeGreaterThan(0);
		await page.screenshot({ path: `../harness-local/scratch/notebook-tabs/terra-visible-${testInfo.project.name || 'browser'}-${width}.png` });
	}
});

test('note tabs keep their order and support keyboard movement and adjacent close', async ({ page, baseURL, request }) => {
	for (const title of ['First tab', 'Second tab', 'Third tab']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title, body: `${title} writing.` } });
		await new Promise((resolve) => setTimeout(resolve, 5)); // Distinct creation times establish the initial tab.
	}
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open First tab', exact: true }).click();
	await page.getByRole('button', { name: 'Open Second tab', exact: true }).click();
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await tabs.getByRole('tab', { name: 'Second tab', exact: true }).focus();
	await page.keyboard.press('ArrowLeft');
	await expect(tabs.getByRole('tab', { name: 'First tab', exact: true })).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('First tab');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await page.keyboard.press('Home');
	await expect(tabs.getByRole('tab', { name: 'Third tab', exact: true })).toBeFocused();
	await page.keyboard.press('End');
	await expect(tabs.getByRole('tab', { name: 'Second tab', exact: true })).toBeFocused();
	await page.keyboard.press('ArrowLeft');
	await tabs.getByRole('button', { name: 'Close First tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab', { name: 'Third tab', exact: true })).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Third tab');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab']);
	await tabs.getByRole('button', { name: 'Close Second tab tab', exact: true }).click();
	await expect(tabs.getByRole('button', { name: 'Close Third tab tab', exact: true })).toBeDisabled();
	await expect(page.locator('.library-row')).toHaveCount(3); // Closing is not deleting.
});

test('switching and creating notes clears the previous link fragment and read mode', async ({ page, baseURL, request }) => {
	for (const [title, body] of [['Fragment owner', 'Owner writing.'], ['Unchanged target', 'Target writing stays exactly here.']]) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title, body } });
	}
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Fragment owner', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' [[Unc');
	await expect(page.getByLabel('Link a note')).toBeVisible();
	await page.getByRole('button', { name: 'Open Unchanged target', exact: true }).click();
	await expect(page.getByLabel('Link a note')).toHaveCount(0);
	await expect(editor).toHaveText('Target writing stays exactly here.');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Fragment owner', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Fragment owner');
	await expect(editor).toContainText('Owner writing. [[Unc');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type('h');
	await expect(page.getByLabel('Link a note')).toBeVisible();
	await page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'New note', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Untitled note');
	await expect(page.getByLabel('Link a note')).toHaveCount(0);
});
