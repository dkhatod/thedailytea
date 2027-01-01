import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

const JS_SOURCE = '30000000-0000-4000-8000-000000000001';
const NATIVE_SOURCE = '30000000-0000-4000-8000-000000000002';
const PAPER = '00000000-0000-4000-8000-000000000001';
const path = (id: string) => `/papers/${PAPER}/sources?settings=${encodeURIComponent(id)}`;
const feedUrl = 'https://example.com/feed.xml';
const jsonEditor = (page: Page) => page.getByRole('textbox', { name: 'Configuration · secrets excluded' });
const save = (page: Page) => page.getByRole('button', { name: 'Save changes', exact: true });
const showJson = (page: Page) => page.getByRole('button', { name: '{ } JSON' }).click();
const showForm = (page: Page) => page.getByRole('button', { name: 'Form', exact: true }).click();
const readConfig = async (page: Page) => {
	try {
		return JSON.parse(await jsonEditor(page).inputValue());
	} catch (cause) {
		throw new Error('The settings editor must contain valid JSON.', { cause });
	}
};

async function openSettings(page: Page, id = JS_SOURCE, { hydrated = true } = {}) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto(path(id));
	// The server sends <dialog open>, which is visible before any JavaScript runs.
	// Typing into it then loses the value when hydration resets inputs to state, so
	// wait for the attachment's showModal() as the signal that the page is live.
	if (hydrated) {
		await expect
			.poll(() => page.locator('dialog.popup').evaluate((node) => node.matches(':modal')))
			.toBe(true);
	}
}

async function submit(page: Page) {
	await Promise.all([
		// The card is a sources-route action now: POST /sources?settings=<id>&/save.
		page.waitForResponse((response) => response.request().method() === 'POST' && response.url().includes('/save')),
		save(page).click()
	]);
}

test('opens a native modal with identity, compact controls, defaults and keyboard dismissal @smoke', async ({ page }) => {
	await openSettings(page);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await expect(dialog).toBeVisible();
	// toBeVisible passes on the server-rendered <dialog open>, which is non-modal;
	// the attachment promotes it a frame or so later, so poll rather than race.
	await expect.poll(() => dialog.evaluate((node) => node.matches(':modal'))).toBe(true);
	await expect(dialog.getByText(feedUrl, { exact: true })).toBeVisible();
	await expect(dialog.getByRole('textbox', { name: 'Feed URL' })).toHaveCount(0);
	await expect(dialog.getByRole('checkbox', { name: 'Full article text' })).toBeChecked();
	await expect(dialog.getByRole('checkbox', { name: 'Include images' })).not.toBeChecked();
	await expect(dialog.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('20');
	await expect(save(page)).toBeDisabled();
	await page.screenshot({ path: '../harness-local/scratch/source-settings-controls.png', fullPage: true });
	await showJson(page);
	expect(await readConfig(page)).toMatchObject({ url: feedUrl, full_text: true, include_images: false, max_items: 20, refresh: 'auto' });
	await expect(save(page)).toBeDisabled();
	await page.keyboard.press('Escape');
	await expect(page).toHaveURL(/\/sources$/);
	// The card was opened from a direct URL, so its state was rendered by the
	// route load; closing must refetch, not just change the URL.
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toHaveCount(0);
});

test('closes from the × and from Cancel on a direct-URL card, staying on the paper', async ({ page }) => {
	await openSettings(page);
	await page.getByRole('link', { name: 'Close source settings' }).click();
	await expect(page).toHaveURL(/\/sources$/);
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toHaveCount(0);
	// A save moves the settings into navigation state; closing afterwards must
	// still replace the entry and refetch, not step back out of the site.
	await page.goto(path(JS_SOURCE));
	await expect
		.poll(() => page.locator('dialog.popup').evaluate((node) => node.matches(':modal')))
		.toBe(true);
	await page.getByRole('textbox', { name: 'Display label' }).fill('Closed after save');
	await submit(page);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await page.getByRole('link', { name: 'Cancel' }).click();
	await expect(page).toHaveURL(/\/sources$/);
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toHaveCount(0);
});

test('syncs JSON and controls, validates, and supports JSON undo', async ({ page }) => {
	await openSettings(page);
	await page.getByRole('textbox', { name: 'Display label' }).fill('Morning feed');
	await page.getByRole('spinbutton', { name: 'Max items' }).fill('37');
	await showJson(page);
	const config = await readConfig(page);
	expect(config).toMatchObject({ display_label: 'Morning feed', max_items: 37 });
	await jsonEditor(page).fill(JSON.stringify({ ...config, max_items: 501 }));
	await expect(save(page)).toBeDisabled();
	await jsonEditor(page).fill('{');
	await expect(save(page)).toBeDisabled();
	await expect(page.getByRole('button', { name: 'Form', exact: true })).toBeDisabled();
	await expect(page.getByText('Unsaved changes', { exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Undo', exact: true }).click();
	expect(await readConfig(page)).toEqual(config);
	await jsonEditor(page).fill(JSON.stringify({ ...config, display_label: 'Evening feed', max_items: 42, filters: { category: 'science' } }));
	// No apply step: the editor writes through as you type, so one Save covers both views.
	await showForm(page);
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Evening feed');
	await expect(page.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('42');
});

test('native checkbox controls work by label and keyboard', async ({ page }) => {
	await openSettings(page);
	const checkbox = page.getByRole('checkbox', { name: 'Full article text' });
	const before = await checkbox.isChecked();
	await page.getByText('Full article text', { exact: true }).click();
	await expect(checkbox).toBeChecked({ checked: !before });
	await checkbox.focus();
	await page.keyboard.press('Space');
	await expect(checkbox).toBeChecked({ checked: before });
});

test('saves sparse resets and JSON-only fields without materializing defaults or exposing secrets', async ({ page }) => {
	await openSettings(page);
	await showJson(page);
	const config = await readConfig(page);
	await jsonEditor(page).fill(JSON.stringify({ ...config, filters: { category: 'science' }, max_items: 73 }));
	await showForm(page);
	await expect(page.getByRole('button', { name: 'Reset Max items', exact: true })).toBeVisible();
	await page.getByRole('textbox', { name: 'Display label' }).fill('Saved sparse label');
	await page.getByRole('button', { name: 'Reset Max items', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Reset Max items', exact: true })).toHaveCount(0);
	await page.getByRole('button', { name: 'Replace API key' }).click();
	await page.getByLabel('API key', { exact: true }).fill('synthetic-test-replacement');
	await showJson(page);
	// The reset removed the override; the JSON view shows the schema default again.
	expect((await readConfig(page)).max_items).toBe(20);
	await expect(jsonEditor(page)).not.toHaveValue(/synthetic-test-replacement/);
	await submit(page);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await page.reload();
	await expect(page.getByLabel('Stored secret')).toBeVisible();
	await page.getByRole('button', { name: 'Replace API key' }).click();
	await expect(page.getByLabel('API key', { exact: true })).toHaveValue('');
	// Saved sparse: max_items and full_text were not materialized, so no Reset
	// buttons render for them (Reset only exists for fields that hold a
	// default). The real override did persist.
	await expect(page.getByRole('button', { name: 'Reset Max items', exact: true })).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Reset Full article text', exact: true })).toHaveCount(0);
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Saved sparse label');
	await showJson(page);
	const saved = await readConfig(page);
	expect(saved.filters).toEqual({ category: 'science' });
	await expect(save(page)).toBeDisabled();
});

test('fits a narrow viewport without horizontal overflow', async ({ page }) => {
	await page.setViewportSize({ width: 320, height: 640 });
	await openSettings(page);
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
	expect(await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
	await showJson(page);
	expect(await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
	await expect(save(page)).toBeVisible();
});

test('saving JSON establishes a new Undo baseline', async ({ page }) => {
	await openSettings(page);
	await showJson(page);
	const config = await readConfig(page);
	await jsonEditor(page).fill(JSON.stringify({ ...config, display_label: 'Saved JSON baseline' }));
	await submit(page);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Undo', exact: true }).click();
	expect((await readConfig(page)).display_label).toBe('Saved JSON baseline');
	await expect(save(page)).toBeDisabled();
});

test('navigating between sources does not reuse a saved draft', async ({ page }) => {
	await openSettings(page);
	// The reusable fixture server may retain the native-form save from a prior run.
	// Compare with this source's own stored value, not an assumed empty database.
	const response = await page.request.get(`/api/sources/${NATIVE_SOURCE}/settings`);
	expect(response.ok()).toBe(true);
	const target = await response.json();
	const targetLabel = target.config.display_label ?? '';
	expect(targetLabel).not.toBe('First source only');
	await page.getByRole('textbox', { name: 'Display label' }).fill('First source only');
	await submit(page);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await page.getByRole('dialog').evaluate((node, href) => {
		const link = document.createElement('a');
		link.href = href;
		link.textContent = 'Other source';
		node.append(link);
	}, path(NATIVE_SOURCE));
	await page.getByRole('link', { name: 'Other source' }).click();
	await expect(page).toHaveURL(path(NATIVE_SOURCE));
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue(targetLabel);
});

test('home popup preserves the original DOM, scroll, draft and focus; saves stay local', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.setViewportSize({ width: 540, height: 360 });
	await page.goto('/sources?job=popup-working');
	await page.getByText('Add a source', { exact: true }).click();
	await page.getByLabel('Paste a link').fill('keep this draft');
	const trigger = page.locator(`a[href="${path(JS_SOURCE)}"]`);
	await trigger.scrollIntoViewIfNeeded();
	await page.evaluate(() => { (window as any).originalHome = document.querySelector('main'); });
	const scroll = await page.evaluate(() => scrollY);
	expect(scroll).toBeGreaterThan(0);
	const routeReads: string[] = [];
	page.on('request', (request) => {
		if (request.url().includes('/sources/__data.json')) routeReads.push(request.url());
	});
	await trigger.click();
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
	expect(routeReads).toEqual([]); // A release must not start a second, full navigation.
	expect(await page.evaluate(() => (window as any).originalHome === document.querySelector('main'))).toBe(true);
	await expect(page.locator('meta[http-equiv="refresh"]')).toHaveCount(0);
	await page.getByRole('textbox', { name: 'Display label' }).fill('Popup saved baseline');
	await submit(page);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await expect(save(page)).toBeDisabled();
	await showJson(page);
	await page.getByRole('button', { name: 'Undo', exact: true }).click();
	expect((await readConfig(page)).display_label).toBe('Popup saved baseline');
	await page.keyboard.press('Escape');
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect(trigger).toBeFocused();
	await expect(page.getByLabel('Paste a link')).toHaveValue('keep this draft');
	expect(await page.evaluate(() => scrollY)).toBe(scroll);
	await expect(page.locator('meta[http-equiv="refresh"]')).toHaveCount(1);
	const freshRead = page.waitForResponse((response) => response.request().method() === 'GET' && response.url().includes(`/api/sources/${JS_SOURCE}/settings`));
	await trigger.click();
	expect((await freshRead).headers()['cache-control']).toContain('no-store');
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Popup saved baseline');
	await expect(save(page)).toBeDisabled();
	await page.goBack();
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect(trigger).toBeFocused();
	await page.goForward();
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Popup saved baseline');
	await expect(save(page)).toBeDisabled();
	await page.keyboard.press('Escape');
});

test('mode changes interpolate height and opacity, cancel cleanly and respect reduced motion', async ({ page }) => {
	await openSettings(page);
	const card = page.locator('.source-settings-card');
	const initial = (await card.boundingBox())!;
	const before = initial.height;
	await showJson(page);
	// Sample every frame across the transition: a single sample can land before the
	// animation starts, which says nothing about whether it interpolates.
	const samples = await card.evaluate(async (node) => {
		const frames: Array<{ height: number; width: number; transform: string; opacity: number; animations: number }> = [];
		for (let frame = 0; frame < 16; frame++) {
			await new Promise((resolve) => requestAnimationFrame(resolve));
			const panel = node.querySelector('.json-panel')?.parentElement;
			if (!panel) throw new Error('json panel is missing');
			const box = node.getBoundingClientRect();
			frames.push({ height: box.height, width: box.width, transform: getComputedStyle(panel).transform, opacity: Number(getComputedStyle(panel).opacity), animations: node.getAnimations({ subtree: true }).length });
		}
		return frames;
	});
	const mid = samples.find((frame) => frame.opacity > 0 && frame.opacity < 1 && frame.animations > 0);
	if (!mid) throw new Error('no mid-transition frame was captured');
	expect(mid.transform).toBe('none');
	expect(mid.width).toBe(initial.width);
	await expect.poll(async () => card.evaluate((node) => node.getAnimations({ subtree: true }).length)).toBe(0);
	const after = (await card.boundingBox())!.height;
	const shortest = Math.min(before, after);
	const tallest = Math.max(before, after);
	expect(samples.filter((frame) => frame.height > shortest && frame.height < tallest).length).toBeGreaterThan(0);
	await page.getByRole('button', { name: 'Form', exact: true }).evaluate((node) => (node as HTMLButtonElement).click());
	await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(resolve)));
	await page.getByRole('button', { name: '{ } JSON' }).evaluate((node) => (node as HTMLButtonElement).click());
	await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(resolve)));
	await page.getByRole('button', { name: 'Form', exact: true }).evaluate((node) => (node as HTMLButtonElement).click());
	await expect.poll(async () => card.evaluate((node) => node.getAnimations({ subtree: true }).length)).toBe(0);
	await expect(page.getByRole('textbox', { name: 'Display label' })).toBeVisible();
	await expect(jsonEditor(page)).toBeHidden();
	expect((await card.boundingBox())!.height).toBeCloseTo(before, 0);
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await showJson(page);
	expect(await card.evaluate((node) => node.getAnimations({ subtree: true }).length)).toBe(0);
});

test('popup errors preserve the draft; textarea, secret and viewport resizing settle without effects', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	await page.locator(`a[href="${path(JS_SOURCE)}"]`).click();
	const dialog = page.getByRole('dialog', { name: 'Source settings' });
	await page.getByRole('textbox', { name: 'Display label' }).fill('server-rejected-label');
	await submit(page);
	await expect(dialog.getByRole('alert')).toBeVisible();
	await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('server-rejected-label');
	await expect(page.getByText('Unsaved changes', { exact: true })).toBeVisible();
	await page.getByRole('textbox', { name: 'Display label' }).fill('Accepted after failure');
	await page.getByRole('button', { name: 'Replace API key' }).click();
	await expect(page.getByLabel('API key', { exact: true })).toBeFocused();
	await showJson(page);
	await jsonEditor(page).evaluate((node) => { node.style.height = '420px'; });
	await page.setViewportSize({ width: 320, height: 360 });
	await expect.poll(async () => dialog.evaluate((node) => node.getAnimations({ subtree: true }).length)).toBe(0);
	expect(await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);
	await save(page).scrollIntoViewIfNeeded();
	await expect(save(page)).toBeVisible();
	await submit(page);
	await expect(dialog.getByRole('alert')).toHaveCount(0);
	await expect(page.getByText('Saved. Takes effect on the next generate.', { exact: true })).toBeVisible();
	await page.keyboard.press('Tab');
	// Native WebKit may Tab to browser chrome after Save becomes disabled.
	// That leaves document.hasFocus() false; it must never focus the paper behind the modal.
	const focus = await dialog.evaluate((node) => ({
		inside: node.contains(document.activeElement), documentFocused: document.hasFocus()
	}));
	expect(focus.inside || !focus.documentFocused).toBe(true);
	if (!focus.documentFocused) {
		await page.keyboard.press('Shift+Tab');
		await expect.poll(() => dialog.evaluate((node) => node.contains(document.activeElement))).toBe(true);
	}
	await page.screenshot({ path: '../harness-local/scratch/source-popup-short-phone.png', fullPage: true });
});

test('leaving home aborts a pending popup load instead of navigating back', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	await page.route(`**/api/sources/${JS_SOURCE}/settings`, async (route) => {
		const response = await route.fetch();
		await held;
		await route.fulfill({ response });
	});
	const read = page.waitForRequest(`**/api/sources/${JS_SOURCE}/settings`);
	const aborted = page.waitForEvent('requestfailed', (request) => request.url().includes(`/api/sources/${JS_SOURCE}/settings`));
	try {
		await page.locator(`a[href="${path(JS_SOURCE)}"]`).click();
		await read;
		await expect(page.getByRole('dialog')).toHaveCount(0);
		await page.getByRole('link', { name: 'Read it', exact: true }).click();
		await aborted;
		await expect(page).toHaveURL(/\/editions\/3/);
	} finally {
		release();
	}
	await page.unrouteAll({ behavior: 'wait' });
	await expect(page).toHaveURL(/\/editions\/3/);
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toHaveCount(0);
});

test('dims the paper with one veil, refreshed or opened in place', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	const paint = () => page.evaluate(() => {
		const veil = document.querySelector<HTMLElement>('.veil');
		const node = document.querySelector<HTMLDialogElement>('dialog.popup');
		if (!veil || !node) throw new Error('settings popup is missing');
		return {
			veil: getComputedStyle(veil).backgroundColor,
			backdrop: getComputedStyle(node, '::backdrop').backgroundColor
		};
	});
	const dim = { veil: 'rgba(39, 33, 23, 0.18)', backdrop: 'rgba(0, 0, 0, 0)' };

	// Refreshed: the paper is rendered by the route, so a reload of the card shows
	// the page it was opened over. The native backdrop must stay clear or the two
	// dims would stack darker than the popup.
	await page.goto(path(JS_SOURCE));
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
	expect(await paint()).toEqual(dim);
	await expect(page.getByRole('heading', { name: 'Sources', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Log out' })).toBeAttached();

	// Opened in place: same veil, same clear backdrop — one appearance, not two.
	await page.goto('/sources');
	await page.locator(`a[href="${path(JS_SOURCE)}"]`).click();
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
	expect(await paint()).toEqual(dim);
});

test('starts the settings read on hover intent; the press opens without a second read', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	// Wait for hydration before controlling timers: SSR links are visible first.
	await page.getByText('Add a source', { exact: true }).click();
	await page.getByLabel('Paste a link').fill('hover regression');
	await page.clock.install();
	const gear = page.locator(`a[href="${path(JS_SOURCE)}"]`);
	let settingsReads = 0;
	const routeReads: string[] = [];
	page.on('request', (request) => {
		if (request.method() === 'GET' && request.url().includes('/api/sources/') && request.url().includes('/settings')) settingsReads += 1;
		if (request.url().includes('/sources/__data.json')) routeReads.push(request.url());
	});
	const read = page.waitForRequest((request) =>
		request.method() === 'GET' && request.url().includes('/api/sources/') && request.url().includes('/settings')
	);
	await gear.hover();
	// Exercise both the inherited SvelteKit hover preload (20 ms) and our
	// settings-only dwell (120 ms), independent of runner/click timing.
	await page.clock.runFor(200);
	await read; // The hover read starts before any press.
	expect(routeReads).toEqual([]);
	await gear.click();
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
	expect(routeReads).toEqual([]);
	expect(settingsReads).toBe(1); // deduped: hover read and press share one fetch
});

test('waits for the complete card without a loading shell or opening animation', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	await page.route(`**/api/sources/${JS_SOURCE}/settings`, async (route) => {
		const response = await route.fetch();
		await held;
		await route.fulfill({ response });
	});
	const read = page.waitForRequest(`**/api/sources/${JS_SOURCE}/settings`);
	try {
		await page.locator(`a[href="${path(JS_SOURCE)}"]`).click();
		await read;
		await expect(page.getByRole('dialog')).toHaveCount(0);
		await expect(page.getByText('Loading settings…', { exact: true })).toHaveCount(0);
		release();
		const dialog = page.getByRole('dialog', { name: 'Source settings' });
		await expect(dialog.getByRole('textbox', { name: 'Display label' })).toBeVisible();
		expect(await dialog.evaluate((node) => getComputedStyle(node).animationName)).toBe('none');
		expect(await dialog.evaluate((node) => node.getAnimations().length)).toBe(0);
	} finally {
		release();
		await page.unrouteAll({ behavior: 'wait' });
	}
});

test('opens on pointerdown before the pointer is released', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	const gear = page.locator(`a[href="${path(JS_SOURCE)}"]`);
	await gear.hover();
	await page.mouse.down();
	try {
		await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
	} finally {
		await page.mouse.up();
	}
});

test('opens the card from the keyboard', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.goto('/sources');
	await page.locator(`a[href="${path(JS_SOURCE)}"]`).focus();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('dialog', { name: 'Source settings' })).toBeVisible();
});

test.describe('native form fallback', () => {
	test.use({ javaScriptEnabled: false });
	test('paints the veil and centres the card with JavaScript disabled', async ({ page }) => {
		await openSettings(page, JS_SOURCE, { hydrated: false });
		const dialog = page.getByRole('dialog', { name: 'Source settings' });
		await expect(dialog).toBeVisible();
		// This is the pre-hydration state. The dim has to come from CSS: a
		// ::backdrop cannot exist until showModal() runs, and that gap left the
		// card on bare white for about a second after a refresh.
		const paint = await page.evaluate(() => {
			const veil = document.querySelector<HTMLElement>('.veil');
			const node = document.querySelector<HTMLDialogElement>('dialog.popup');
			if (!veil || !node) throw new Error('settings shell is missing');
			const box = node.getBoundingClientRect();
			return {
				veil: getComputedStyle(veil).backgroundColor,
				dimmed: getComputedStyle(veil).position === 'fixed',
				centred: Math.abs((box.left + box.right) / 2 - window.innerWidth / 2) < 2
			};
		});
		expect(paint).toEqual({ veil: 'rgba(39, 33, 23, 0.18)', dimmed: true, centred: true });
		// The paper renders behind the card without JavaScript too.
		await expect(page.getByRole('heading', { name: 'Sources', exact: true })).toBeVisible();
	});
	test('saves settings without JavaScript', async ({ page }) => {
		await openSettings(page, NATIVE_SOURCE, { hydrated: false });
		await page.getByRole('textbox', { name: 'Display label' }).fill('Native form label');
		await page.getByRole('spinbutton', { name: 'Max items' }).fill('19');
		await page.getByRole('checkbox', { name: 'Include images' }).check();
		await page.getByRole('combobox', { name: 'Refresh' }).selectOption('hourly');
		await Promise.all([page.waitForNavigation(), save(page).click()]);
		await page.reload();
		await expect(page.getByRole('textbox', { name: 'Display label' })).toHaveValue('Native form label');
		await expect(page.getByRole('spinbutton', { name: 'Max items' })).toHaveValue('19');
		await expect(page.getByRole('checkbox', { name: 'Include images' })).toBeChecked();
		await expect(page.getByRole('combobox', { name: 'Refresh' })).toHaveValue('hourly');
	});
});
