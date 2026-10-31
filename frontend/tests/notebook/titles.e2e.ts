import { expect, test } from '@playwright/test';
import { FAKE_API, libraryPanel, openReferenceNotebook, resetFakeApi, sessionFor, useSession } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('title drafts stay local until commit and Escape cancels without a PATCH', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	const patches: Record<string, unknown>[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && req.url().endsWith(`/api/notes/${working.id}`)) patches.push(req.postDataJSON());
	});
	const title = page.getByLabel('Note title');
	await title.fill('Tentative title');
	await page.waitForTimeout(700);
	await expect(page.getByRole('button', { name: 'Open Working note', exact: true })).toBeVisible();
	await expect(page.getByRole('tab', { name: 'Working note', exact: true })).toBeVisible();
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	await title.press('Escape');
	await expect(title).toHaveValue('Working note');
	await page.waitForTimeout(700);
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
});

test('title Enter and blur normalize once, persist, and keep durable links and writing', async ({ page, baseURL, request }) => {
	const { working, field, headers } = await openReferenceNotebook(page, baseURL, request);
	const patches: { id: string; data: Record<string, unknown> }[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(req.url())) patches.push({ id: req.url().split('/').at(-1)!, data: req.postDataJSON() });
	});
	const title = page.getByLabel('Note title');
	await title.fill('  Renamed   working\n note  ');
	await title.press('Enter');
	await expect(title).toHaveValue('Renamed working note');
	await expect(page.getByLabel('Markdown note')).toBeFocused();
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => p.id === working.id && 'title' in p.data).map(p => p.data.title)).toEqual(['Renamed working note']);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Renamed working note', exact: true }).click();
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await title.fill(' Field   renamed ');
	await page.getByLabel('Markdown note').click();
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => p.id === field.id && 'title' in p.data).map(p => p.data.title)).toEqual(['Field renamed']);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Field renamed', exact: true }).click();
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await page.getByRole('link', { name: 'A second reference', exact: true }).click();
	await expect(page.locator('#writing-title')).toHaveText('Renamed working note');
	const saved = await request.get(`${FAKE_API}/v1/notes/${working.id}`, { headers });
	expect((await saved.json()).body).toBe('Working note writing stays here.');
});

test('title switching and validation keep edits on their original note', async ({ page, baseURL, request }) => {
	const { working, field, headers } = await openReferenceNotebook(page, baseURL, request);
	const patches: { id: string; data: Record<string, unknown> }[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(req.url())) patches.push({ id: req.url().split('/').at(-1)!, data: req.postDataJSON() });
	});
	const title = page.getByLabel('Note title');
	await title.fill('Old note renamed');
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await expect(title).toHaveValue('Field note');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => 'title' in p.data)).toEqual([{ id: working.id, data: { title: 'Old note renamed' } }]);
	await title.fill('   ');
	await title.press('Enter');
	await expect(title).toHaveValue('Field note');
	await page.waitForTimeout(600);
	expect(patches.filter(p => 'title' in p.data)).toHaveLength(1);
	await expect(title).toHaveAttribute('maxlength', '200');
	const saved = await request.get(`${FAKE_API}/v1/notes/${field.id}`, { headers });
	expect((await saved.json()).title).toBe('Field note');
	await title.fill('Uncommitted before programmatic change');
	await page.getByRole('button', { name: 'Open Third note', exact: true }).evaluate((button: HTMLElement) => button.click());
	await expect(title).toHaveValue('Third note');
	await title.press('Enter');
	await page.waitForTimeout(600);
	const titlePatches = patches.filter(p => 'title' in p.data);
	expect(titlePatches[0]).toEqual({ id: working.id, data: { title: 'Old note renamed' } });
	expect(titlePatches.every(patch => patch.id !== 'note-3')).toBe(true);
});

test('title drafts survive body save acknowledgements and IME keys', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	const patches: Record<string, unknown>[] = [];
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') {
			const patch = route.request().postDataJSON();
			patches.push(patch);
			if ('body' in patch) { waiting = true; await held; }
		}
		await route.continue();
	});
	await page.getByLabel('Markdown note').click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added writing.');
	await expect.poll(() => waiting).toBe(true);
	const title = page.getByLabel('Note title');
	await title.fill('Composition draft');
	try {
		release();
		await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
		await expect(title).toHaveValue('Composition draft');
		for (const key of ['Enter', 'Escape']) {
			await title.dispatchEvent('keydown', { key, isComposing: true, bubbles: true, cancelable: true });
			await expect(title).toBeFocused();
			await expect(title).toHaveValue('Composition draft');
		}
		await title.dispatchEvent('keydown', { key: 'Enter', keyCode: 229, bubbles: true, cancelable: true });
		await expect(title).toBeFocused();
		await expect(title).toHaveValue('Composition draft');
		expect(patches.filter(patch => 'title' in patch)).toHaveLength(0);
		await title.press('Escape');
		await expect(title).toHaveValue('Working note');
		await expect(page.getByLabel('Markdown note')).toContainText('Added writing.');
	} finally { release(); }
});

for (const pane of ['Notes library', 'Reference margin']) {
	for (const composition of ['isComposing', 'keyCode 229']) {
		test(`title ${composition} Escape leaves the narrow ${pane} and draft alone`, async ({ page, baseURL, request }) => {
			await page.setViewportSize({ width: 390, height: 844 });
			const { working } = await openReferenceNotebook(page, baseURL, request);
			const patches: Record<string, unknown>[] = [];
			page.on('request', req => {
				if (req.method() === 'PATCH' && req.url().endsWith(`/api/notes/${working.id}`)) patches.push(req.postDataJSON());
			});
			const title = page.getByLabel('Note title');
			const toggle = page.getByRole('button', { name: pane, exact: true });
			const opened = pane === 'Notes library' ? libraryPanel(page) : toggle;
			await toggle.evaluate((button: HTMLElement) => button.click());
			await expect(opened).toBeVisible();
			// The overlay makes writing inert; focus a visible pane control before
			// synthetic propagation checks, which do not model a real IME session.
			await expect(title).not.toBeFocused();
			const paneControl = pane === 'Notes library'
				? page.getByRole('searchbox', { name: 'Search all notes' })
				: page.getByRole('tab', { name: 'Links', exact: true });
			await paneControl.focus();
			await expect(paneControl).toBeFocused();
			await title.evaluate((field: HTMLTextAreaElement) => {
				field.value = 'Canceled title';
				field.dispatchEvent(new Event('input', { bubbles: true }));
			});
			const { defaultPrevented, focusUnchanged } = await title.evaluate((field, composition) => {
				const focusBefore = document.activeElement;
				const event = new KeyboardEvent('keydown', {
					key: 'Escape', bubbles: true, cancelable: true,
					...(composition === 'isComposing' ? { isComposing: true } : { keyCode: 229 })
				});
				field.dispatchEvent(event);
				return { defaultPrevented: event.defaultPrevented, focusUnchanged: document.activeElement === focusBefore };
			}, composition);
			await expect(opened).toBeVisible();
			expect(focusUnchanged).toBe(true);
			await expect(title).toHaveValue('Canceled title');
			expect(defaultPrevented).toBe(false);
			await page.waitForTimeout(700);
			expect(patches.filter(patch => 'title' in patch)).toEqual([]);
			await title.dispatchEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true });
			await expect(opened).toBeVisible();
			await expect(title).toHaveValue('Working note');
			await expect(title).not.toBeFocused();
			await page.waitForTimeout(700);
			expect(patches.filter(patch => 'title' in patch)).toEqual([]);
		});
	}
}

test('a failed committed title remains visible until the next user retry', async ({ page, baseURL, request }) => {
	const { working, headers } = await openReferenceNotebook(page, baseURL, request);
	let attempts = 0;
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') { attempts++; await route.fulfill({ status: 503, body: '{}' }); }
		else await route.continue();
	});
	const title = page.getByLabel('Note title');
	await title.fill('Retry title');
	await title.press('Enter');
	await expect(page.getByRole('alert')).toContainText('Could not save. Your words are still here.');
	await page.waitForTimeout(900);
	expect(attempts).toBe(1);
	await page.unroute(`**/api/notes/${working.id}`);
	await page.getByLabel('Markdown note').click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Retry.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const saved = await request.get(`${FAKE_API}/v1/notes/${working.id}`, { headers });
	expect((await saved.json()).title).toBe('Retry title');
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Open Retry title', exact: true })).toBeVisible();
});
