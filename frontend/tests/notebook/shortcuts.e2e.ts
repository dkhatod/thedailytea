import { expect, test } from '@playwright/test';
import { FAKE_API, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('shortcut library search preserves its query and cedes an open palette', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const search = page.getByRole('searchbox', { name: 'Search all notes' });
	await search.fill('title:Working');
	await page.getByLabel('Note title').focus();
	await page.keyboard.press('Control+Shift+p');
	await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
	await page.keyboard.press('Control+k');
	await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
	await expect(search).toBeFocused();
	await expect(search).toHaveValue('title:Working');
});

test('shortcut narrow library replaces the open palette and preserves its query', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	await page.keyboard.press('Control+k');
	const search = page.getByRole('searchbox', { name: 'Search all notes' });
	await search.fill('title:Working');
	await page.keyboard.press('Control+o');
	await expect(page.getByRole('combobox', { name: 'Switch to a note' })).toBeFocused();
	await page.keyboard.press('Control+k');
	await expect(search).toBeVisible();
	await expect(search).toBeFocused();
	await expect(search).toHaveValue('title:Working');
	expect(await search.evaluate(el => !!el.closest('[inert]'))).toBe(false);
	await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
});

test('shortcut narrow create from source preserves the unfinished comment and exposes writing', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByLabel('Edit comment', { exact: true }).fill('An unfinished margin thought.');
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	await field.fill('A narrow thought');
	await field.press('Enter');
	const title = page.getByLabel('Note title');
	await expect(title).toHaveValue('A narrow thought');
	await expect(title).toBeVisible();
	await expect(title).toBeFocused();
	expect(await title.evaluate(el => !!el.closest('[inert]'))).toBe(false);
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
	await page.keyboard.press('Control+o');
	await field.fill('Working note');
	await field.press('Enter');
	await expect(title).toHaveValue('Working note');
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await expect(source.getByLabel('Edit comment', { exact: true })).toHaveValue('An unfinished margin thought.');
});

test('shortcut quick switch prefers notes and suppresses normalized duplicate creation', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByLabel('Note title').focus();
	await page.keyboard.press('Control+o');
	const palette = page.getByRole('dialog', { name: 'Command palette' });
	const field = palette.getByRole('combobox', { name: 'Switch to a note' });
	await expect(field).toBeFocused();
	await field.fill('  ＷＯＲＫＩＮＧ   note  ');
	await expect(palette.getByRole('button', { name: /Create/ })).toHaveCount(0);
	await field.fill('Field');
	await expect(palette.getByRole('option').first()).toContainText('Field note');
	await field.press('Enter');
	await expect(page.getByLabel('Note title')).toHaveValue('Field note');
	await expect(page.getByLabel('Note title')).toBeFocused();
	await page.keyboard.press('Control+o');
	await field.fill('A new thought');
	await expect(palette.getByRole('button', { name: 'Create “A new thought” New note' })).toBeVisible();
	await field.press('Enter');
	await expect(page.getByLabel('Note title')).toHaveValue('A new thought');
	await expect(page.getByLabel('Note title')).toBeFocused();
});

test('shortcut modal traps focus, resets modes, respects composition and cancels without writes', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	await title.focus();
	let writes = 0;
	page.on('request', (req) => { if (/\/api\/notes(?:\/|$)/.test(new URL(req.url()).pathname) && ['POST', 'PATCH', 'DELETE'].includes(req.method())) writes++; });
	await page.keyboard.press('Control+o');
	const dialog = page.getByRole('dialog', { name: 'Command palette' });
	const field = dialog.getByRole('combobox');
	await field.fill('note');
	await field.press('ArrowDown');
	await expect(field).toHaveAttribute('aria-activedescendant', 'palette-1');
	await field.fill('Field');
	await expect(field).toHaveAttribute('aria-activedescendant', 'palette-0');
	await expect(dialog.getByRole('option').first()).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Control+Shift+p');
	await expect(field).toHaveValue('');
	await expect(field).toHaveAttribute('aria-label', 'Search notes and commands');
	await page.keyboard.press('Control+o');
	await expect(field).toHaveValue('');
	await field.fill('not yet created');
	await field.dispatchEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true });
	await field.dispatchEvent('keydown', { key: 'Escape', isComposing: true, bubbles: true });
	await expect(dialog).toBeVisible();
	await field.press('Shift+Tab');
	await expect(dialog.locator('button').last()).toBeFocused();
	await page.keyboard.press('Tab');
	await expect(field).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(dialog).toHaveCount(0);
	await expect(title).toBeFocused();
	expect(writes).toBe(0);
});

test('shortcut pending create selects the existing optimistic draft and saves one initial title', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	const creates: Record<string, unknown>[] = [];
	const patches: Record<string, unknown>[] = [];
	await page.route('**/api/notes', async route => {
		if (route.request().method() !== 'POST') return route.continue();
		creates.push(route.request().postDataJSON());
		await held;
		await route.continue();
	});
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postDataJSON());
	});
	try {
		await page.keyboard.press('Control+o');
		const field = page.getByRole('combobox', { name: 'Switch to a note' });
		await field.fill('  A   pending thought  ');
		await field.press('Enter');
		await expect.poll(() => creates.length).toBe(1);
		expect(creates[0].title).toBe('A pending thought');
		expect(creates[0].body).toBe('');
		await expect(page.getByLabel('Note title')).toHaveValue('A pending thought');
		await expect(page.locator('[data-unsaved="1"]')).toBeVisible();
		await page.keyboard.press('Control+o');
		await field.fill(' Ａ   pending thought ');
		const dialog = page.getByRole('dialog', { name: 'Command palette' });
		await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
		await expect(dialog.getByRole('option')).toHaveCount(1);
		await field.press('Enter');
		await expect(page.getByLabel('Note title')).toHaveValue('A pending thought');
		await expect(page.getByLabel('Note title')).toBeFocused();
		expect(creates).toHaveLength(1);
		release();
		await expect(page.locator('[data-unsaved="0"]')).toBeVisible();
		expect(creates).toHaveLength(1);
		expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	} finally { release(); }
});

test('shortcut failed create keeps title and writing until an edit retries the queue', async ({ page, baseURL, request }) => {
	const { headers } = await openReferenceNotebook(page, baseURL, request);
	const creates: Record<string, unknown>[] = [];
	const patches: Record<string, unknown>[] = [];
	await page.route('**/api/notes', async route => {
		if (route.request().method() !== 'POST') return route.continue();
		creates.push(route.request().postDataJSON());
		if (creates.length === 1) return route.fulfill({ status: 503, json: { code: 'unavailable' } });
		await route.continue();
	});
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postDataJSON());
	});
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	await field.fill('  Retry   thought  ');
	await field.press('Enter');
	await expect(page.getByRole('alert')).toContainText('Could not save. Your words are still here.');
	await expect(page.getByLabel('Note title')).toHaveValue('Retry thought');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Words kept through retry.');
	await expect(page.locator('[data-unsaved="0"]')).toBeVisible();
	expect(creates.map(row => row.title)).toEqual(['Retry thought', 'Retry thought']);
	expect(creates[1].body).toBe('Words kept through retry.');
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	const rows = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
	const saved = (Array.isArray(rows) ? rows : rows.items).filter((row: { title: string }) => row.title === 'Retry thought');
	expect(saved).toHaveLength(1);
	expect(saved[0].body).toBe('Words kept through retry.');
	await expect(page.getByLabel('Note title')).toHaveValue('Retry thought');
});

test('shortcut keyboard selection remains visible while moving and filtering long results', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	for (let i = 0; i < 30; i++) await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: `Thought ${String(i).padStart(2, '0')}` } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	const list = page.getByRole('listbox', { name: 'Results' });
	await field.fill('Thought');
	const selectedIsVisible = async () => list.evaluate(el => {
		const row = el.querySelector('[aria-selected="true"]')!;
		const bounds = el.getBoundingClientRect();
		const selected = row.getBoundingClientRect();
		return selected.top >= bounds.top - 1 && selected.bottom <= bounds.bottom + 1;
	});
	for (let i = 0; i < 20; i++) await field.press('ArrowDown');
	await expect.poll(selectedIsVisible).toBe(true);
	await field.fill('Thought 00');
	await expect.poll(selectedIsVisible).toBe(true);
});

test('shortcut routing from focused editor preserves writing for Control and Meta', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+Home');
	const body = await editor.innerText();
	const patches: string[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postData() ?? '');
	});
	for (const modifier of ['Control', 'Meta']) {
		for (const [key, name] of [['Shift+p', 'Search notes and commands'], ['o', 'Switch to a note'], ['k', 'Search all notes']]) {
			await editor.focus();
			await expect(editor).toBeFocused();
			await page.keyboard.press(`${modifier}+${key}`);
			const target = page.getByRole(key === 'k' ? 'searchbox' : 'combobox', { name });
			await expect(target).toBeFocused();
			await expect(editor).toHaveText(body);
			if (key !== 'k') await page.keyboard.press('Escape');
		}
	}
	expect(patches).toEqual([]);
});

test('shortcut capture leaves composition and alternate modifiers alone', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.focus();
	for (const options of [
		{ isComposing: true },
		{ keyCode: 229 },
		{ altKey: true },
		{ altGraphKey: true }
	]) {
		await editor.evaluate((element, modifiers) => {
			const event = new KeyboardEvent('keydown', { key: 'P', ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true, ...modifiers });
			if ('altGraphKey' in modifiers) Object.defineProperty(event, 'getModifierState', { value: (key: string) => key === 'AltGraph' });
			element.dispatchEvent(event);
		}, options);
		// CodeMirror may handle an unclaimed shortcut; check the notebook UI instead.
		await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
	}
});

test('shortcut palette cancellation preserves forward and multiline selection', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' first');
	await page.keyboard.press('Enter');
	await page.keyboard.type('second line');
	for (const keys of [
		['ControlOrMeta+Home', 'Shift+ArrowRight', 'Shift+ArrowRight'],
		['ControlOrMeta+End', 'Shift+ArrowUp']
	]) {
		for (const key of keys) await page.keyboard.press(key);
		const selection = await editor.evaluate(() => {
			const s = window.getSelection()!;
			return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() };
		});
		expect(selection.text.length).toBeGreaterThan(0);
		if (keys.length === 2) expect(selection.text).toContain('\n');
		await page.keyboard.press('Control+Shift+p');
		await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
		await page.keyboard.press('Escape');
		await expect(editor).toBeFocused();
		await expect.poll(() => editor.evaluate(() => {
			const s = window.getSelection()!;
			return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() };
		})).toEqual(selection);
	}
});

test('shortcut command and library detours retain editor DOM selection undo and tab order', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	const order = await tabs.getByRole('tab').allTextContents();
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added');
	await page.keyboard.press('Shift+ArrowLeft');
	await page.keyboard.press('Shift+ArrowLeft');
	await editor.evaluate(element => { const s = window.getSelection()!; (window as any).__shortcutEditor = element; (window as any).__shortcutSelection = { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; });
	await page.keyboard.press('Control+Shift+p');
	await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(editor).toBeFocused();
	await expect.poll(() => editor.evaluate(() => { const s = window.getSelection()!; return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; })).toEqual(await page.evaluate(() => (window as any).__shortcutSelection));
	await page.keyboard.press('Control+k');
	await page.getByRole('searchbox', { name: 'Search all notes' }).fill('title:Working');
	await page.getByLabel('Note title').focus();
	await page.getByLabel('Note title').press('Enter');
	await expect(editor).toBeFocused();
	expect(await editor.evaluate(element => element === (window as any).__shortcutEditor)).toBe(true);
	await expect.poll(() => editor.evaluate(() => { const s = window.getSelection()!; return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; })).toEqual(await page.evaluate(() => (window as any).__shortcutSelection));
	expect(await tabs.getByRole('tab').allTextContents()).toEqual(order);
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).not.toContainText(' Added');
});

test('shortcut result buttons activate with Enter and Space and scrim restores the opener', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	let writes = 0;
	page.on('request', req => { if (/\/api\/notes(?:\/|$)/.test(new URL(req.url()).pathname) && ['POST', 'PATCH', 'DELETE'].includes(req.method())) writes++; });
	for (const key of ['Enter', 'Space']) {
		await title.focus();
		await page.keyboard.press('Control+o');
		const dialog = page.getByRole('dialog', { name: 'Command palette' });
		const field = dialog.getByRole('combobox');
		await field.fill('Field');
		const result = dialog.getByRole('option').first().getByRole('button');
		await field.press('Tab');
		await expect(result).toBeFocused();
		await result.press(key);
		await expect(title).toHaveValue('Field note');
		await expect(title).toBeFocused();
	}
	await page.keyboard.press('Control+o');
	await page.getByRole('button', { name: 'Close command palette' }).click({ position: { x: 5, y: 5 } });
	await expect(title).toBeFocused();
	expect(writes).toBe(0);
});

test('shortcut quick switch excludes metadata and rejects invalid titles', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.keyboard.press('Control+o');
	const dialog = page.getByRole('dialog', { name: 'Command palette' });
	const field = dialog.getByRole('combobox');
	await field.fill('New note');
	await expect(dialog.getByRole('option')).toHaveCount(1);
	await expect(dialog.getByRole('option')).toContainText('Create');
	await field.fill('x'.repeat(201));
	await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
	await field.fill('   ');
	await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
});

test('shortcut screenshots capture visible, contained desktop and narrow palette states', async ({ page, baseURL, request, browserName }, testInfo) => {
	await openReferenceNotebook(page, baseURL, request);
	for (const width of [1440, 390]) {
		await page.setViewportSize({ width, height: 844 });
		await page.keyboard.press('Control+o');
		const field = page.getByRole('combobox', { name: 'Switch to a note' });
		await field.fill('Field');
		await expect(field).toBeFocused();
		await expect(field).toBeVisible();
		expect(await field.evaluate(el => !!el.closest('[inert]'))).toBe(false);
		const panel = page.locator('.palette-panel');
		const box = await panel.boundingBox();
		expect(box).not.toBeNull();
		expect(box!.x).toBeGreaterThanOrEqual(0);
		expect(box!.x + box!.width).toBeLessThanOrEqual(width);
		expect(box!.y).toBeGreaterThanOrEqual(0);
		expect(box!.y + box!.height).toBeLessThanOrEqual(844);
		await expect(panel.getByRole('option').first()).toContainText('Field note');
		await page.screenshot({ path: testInfo.outputPath(`shortcut-${browserName}-${width}.png`), animations: 'disabled' });
		await page.keyboard.press('Escape');
	}
});
