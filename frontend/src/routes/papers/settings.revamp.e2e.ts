import { expect, test, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';

const PROFILE = '00000000-0000-4000-8000-00000000000c';
const COOKIE = 'revamp-e2e';
const headers = { cookie: 'tdt_session=' + COOKIE };
const shots = process.env.SETTINGS_REVAMP_SHOTS ?? '';
const shot = async (page: Page, name: string, fullPage = true) => {
	if (!shots) return;
	mkdirSync(shots, { recursive: true });
	await page.screenshot({ path: join(shots, name), fullPage });
};

async function auditContrast(page: Page) {
	return page.evaluate(() => {
		const parse = (value: string) => {
			const parts = value.match(/[\d.]+/g);
			return parts ? parts.slice(0, 4).map(Number) : null;
		};
		const luminance = (rgb: number[]) => {
			const [r, g, b] = rgb.slice(0, 3).map((n) => n / 255).map((s) => (s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4));
			return r * 0.2126 + g * 0.7152 + b * 0.0722;
		};
		const ratio = (a: number[], b: number[]) => {
			const x = luminance(a);
			const y = luminance(b);
			return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
		};
		const background = (element: Element) => {
			let node: Element | null = element;
			while (node) {
				const computed = getComputedStyle(node).backgroundColor;
				const parts = parse(computed);
				if (parts && (parts.length < 4 || parts[3] > 0.5)) return parts;
				node = node.parentElement;
			}
			return [255, 255, 255];
		};
		const failures: { text: string; ratio: number; color: string; background: string }[] = [];
		for (const el of document.querySelectorAll('.ps-root *')) {
			if (!(el instanceof HTMLElement)) continue;
			if (el.closest('[hidden], .ps-quick-pop:not(.is-open)')) continue;
			if (el.closest('button:disabled, input:disabled, select:disabled')) continue;
			const style = getComputedStyle(el);
			if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) continue;
			const rect = el.getBoundingClientRect();
			if (rect.width === 0 || rect.height === 0 || rect.bottom < 0 || rect.top > innerHeight) continue;
			const text = [...el.childNodes]
				.filter((node) => node.nodeType === 3 && node.textContent?.trim())
				.map((node) => node.textContent?.trim())
				.join(' ');
			if (!text) continue;
			const foreground = parse(style.color);
			if (!foreground) continue;
			const behind = background(el);
			const value = ratio(foreground, behind);
			if (value < 4.5) {
				failures.push({
					text: text.slice(0, 70),
					ratio: Math.round(value * 100) / 100,
					color: style.color,
					background: 'rgb(' + behind.slice(0, 3).join(',') + ')'
				});
			}
		}
		return failures;
	});
}

test.beforeEach(async ({ context, request }) => {
	const reset = await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, { headers });
	expect(reset.ok()).toBeTruthy();
	await context.addCookies([{ name: 'tdt_session', value: COOKIE, url: PREVIEW_URL }]);
});

test('primary construct paper room keeps real sections, honest help, inert Look and accessible contrast', async ({ page }) => {
	const errors: string[] = [];
	page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
	page.on('pageerror', (error) => errors.push(error.message));
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.locator('.ps-root')).toHaveAttribute('data-paper-direction', 'primary-construct');
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('Popup test paper');
	await expect(page.locator('.app')).toHaveAttribute('data-hydrated', 'true');

	const spine = page.getByRole('region', { name: 'Room measure' });
	await expect(spine).toContainText('6 of 7 sections shown');
	await expect(spine).toContainText('Held back');
	await expect(spine).toContainText('Long reads');
	await expect(page.locator('.ps-knob-help')).toContainText('moving a section can also change which section claims a story');
	await expect(page.locator('.ps-knob-help')).toContainText('Collapse only folds this list and changes nothing in the paper');
	await expect(page.getByText('Not built yet')).toBeVisible();
	await expect(page.getByText(/custom sections/i)).toBeVisible();

	const look = page.getByRole('region', { name: 'Look' });
	await expect(look).toContainText(/not saved yet/i);
	await expect(look.locator('[aria-disabled="true"]')).toHaveCount(8);
	await expect(look.getByRole('button')).toHaveCount(0);
	await expect(look.getByRole('combobox')).toHaveCount(0);

	const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
	expect(overflow).toBeLessThanOrEqual(0);
	await shot(page, 'paper-1440.png');

	let failures = await auditContrast(page);
	expect(failures, JSON.stringify(failures.slice(0, 8))).toEqual([]);
	await page.evaluate(() => { document.body.dataset.time = 'night'; });
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await page.waitForTimeout(220);
	failures = await auditContrast(page);
	expect(failures, JSON.stringify(failures.slice(0, 8))).toEqual([]);
	await shot(page, 'paper-night-1440.png');
	await page.evaluate(() => { document.body.dataset.time = 'day'; });

	await page.goto(`/papers/${PROFILE}/settings?view=library`);
	await page.waitForLoadState('networkidle');
	await page.waitForTimeout(260);
	await expect(page.locator('.ps-library')).toBeVisible();
	await expect(page.getByText('files each source by what it publishes')).toBeVisible();
	await expect(page.getByText('your account keeps it')).toBeVisible();
	await shot(page, 'sources-1440.png');
	failures = await auditContrast(page);
	expect(failures, JSON.stringify(failures.slice(0, 8))).toEqual([]);
	expect(errors).toEqual([]);
});

test('room, hidden and reorder save through the live API and read back', async ({ page, request }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.locator('.app')).toHaveAttribute('data-hydrated', 'true');
	const spine = page.getByRole('region', { name: 'Room measure' });

	await page.locator('[data-desk="technology"]').getByRole('button', { name: 'more' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('1 unsaved change');
	await page.getByRole('button', { name: 'Discard' }).click();
	await expect(page.locator('[data-desk="technology"]').getByRole('button', { name: 'usual' })).toHaveAttribute('aria-pressed', 'true');

	await page.locator('[data-desk="technology"]').getByRole('button', { name: 'more' }).click();
	await page.locator('[data-desk="watching"]').getByRole('button', { name: 'Hide Watching' }).click();
	await expect(spine).toContainText('5 of 7 sections shown');
	await page.locator('[data-desk="technology"]').getByRole('button', { name: 'Move Technology up' }).click();
	await expect(page.locator('[data-desk="technology"] .ps-serial')).toHaveAttribute('aria-label', 'Position 1 in the paper');
	await expect(page.locator('[data-desk="technology"]')).toHaveClass(/is-changed/);
	await expect(page.locator('[data-desk="technology"] .ps-changed')).toHaveText('Changed');

	await page.getByRole('button', { name: 'Save changes' }).click();
	const receipt = page.getByTestId('save-receipt');
	await expect(receipt).toContainText('Saved');
	await expect(receipt).toContainText('Sections:');
	await shot(page, 'paper-receipt-1440.png');

	const stored = await request.get(`${FAKE_API}/v1/profiles/${PROFILE}/desks`, { headers });
	expect(stored.ok()).toBeTruthy();
	const desks = ((await stored.json()).desks as { desk_id: string; room: string; hidden: boolean; position: number | null }[]);
	expect(desks.find((one) => one.desk_id === 'technology')).toMatchObject({ room: 'more', position: 0 });
	expect(desks.find((one) => one.desk_id === 'watching')).toMatchObject({ hidden: true });

	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.locator('[data-desk="technology"]').getByRole('button', { name: 'more' })).toHaveAttribute('aria-pressed', 'true');
	await expect(page.locator('[data-desk="technology"] .ps-serial')).toHaveAttribute('aria-label', 'Position 1 in the paper');
	await expect(page.getByRole('button', { name: 'Show Watching' })).toBeVisible();
	await expect(spine).toContainText('5 of 7 sections shown');
});

test('quick add uses live plugins and catalog, keyboard @ picker, previews, feed fallback and honest errors', async ({ page, request }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(`/papers/${PROFILE}/settings`);
	const quick = page.getByRole('region', { name: 'Quick add a source' });
	await expect(quick).toBeVisible();
	await expect(quick.getByRole('link', { name: '@Substack' })).toBeVisible();
	await expect(quick.getByRole('link', { name: '@AllEvents city' })).toBeVisible();
	await expect(quick.getByRole('link', { name: '@Spotify' })).toBeVisible();
	await expect(quick.getByRole('link', { name: '@YouTube' })).toHaveCount(0);
	await expect(quick.getByRole('button', { name: /Catalog/ })).toContainText('2');
	await expect(quick.getByRole('button', { name: 'Add source' })).toBeDisabled();

	const input = quick.getByRole('combobox', { name: 'Add a source' });
	await input.focus();
	await input.type('@all');
	const pop = quick.locator('.ps-quick-pop');
	await expect(pop).toHaveClass(/is-open/);
	const listbox = quick.getByRole('listbox');
	await expect(listbox.getByRole('option')).toHaveCount(1);
	await expect(listbox.getByRole('option').first()).toContainText('@AllEvents city');
	await page.keyboard.press('ArrowDown');
	await expect(listbox.getByRole('option').first()).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Enter');
	await expect(input).toHaveValue('@AllEvents city ');
	await input.type('blacksburg');
	const preview = quick.locator('.ps-preview');
	await expect(preview).toContainText('AllEvents city');
	await expect(preview).toContainText('blacksburg');
	await expect(preview).toContainText('No live item preview is connected yet');
	await expect(quick.getByRole('button', { name: 'Try adding' })).toBeEnabled();
	await shot(page, 'quick-add-preview-1440.png');
	const setupRequest = page.waitForRequest((request) => request.url().includes('?/setupSource') && request.method() === 'POST');
	await quick.getByRole('button', { name: 'Try adding' }).click();
	const setup = await setupRequest;
	const setupBody = setup.postData() ?? '';
	expect(setupBody).toContain('plugin_id');
	expect(setupBody).toContain('all_events');
	expect(setupBody).toContain('blacksburg');

	await page.goto(`/papers/${PROFILE}/settings`);
	const bar = page.getByRole('region', { name: 'Quick add a source' });
	const field = bar.getByRole('combobox', { name: 'Add a source' });
	await field.focus();
	await field.type('https://example.com/blog');
	await expect(bar.locator('.ps-preview')).toContainText('We will try this address as a feed');
	await expect(bar.locator('.ps-preview')).toContainText('no guarantee');
	await expect(bar.locator('.ps-preview')).toContainText('example.com');
	await shot(page, 'quick-add-feed-1440.png');
	await bar.getByRole('button', { name: 'Try adding as feed' }).click();
	await expect(bar.getByRole('status')).toContainText('Following example.com');

	await page.goto(`/papers/${PROFILE}/settings`);
	const second = page.getByRole('region', { name: 'Quick add a source' });
	const input2 = second.getByRole('combobox', { name: 'Add a source' });
	await input2.focus();
	await input2.type('@YouTube MrBeast');
	await expect(second.locator('.ps-preview')).toContainText('That is not a link we can read.');
	await expect(second.getByRole('button', { name: 'Add source' })).toBeDisabled();
	await input2.fill('@Spotify');
	await expect(second.locator('.ps-preview')).toContainText('connects your account in Sources.');
	await expect(second.getByRole('link', { name: 'Open Sources to connect' })).toHaveAttribute('href', `/papers/${PROFILE}/sources`);
	await expect(second.getByRole('button', { name: 'Add source' })).toBeDisabled();
	await input2.fill('https://instagram.com/foo');
	await expect(second.locator('.ps-preview')).toContainText('No plugin found for instagram.com.');
	await expect(second.getByRole('button', { name: 'Add source' })).toBeDisabled();

	await page.goto(`/papers/${PROFILE}/settings?view=library`);
	const lib = page.getByRole('region', { name: 'Quick add a source' });
	await lib.getByRole('button', { name: /Catalog/ }).click();
	const options = lib.getByRole('option');
	await expect(options).toHaveCount(5);
	for (const text of ['@Substack', '@AllEvents city', '@Spotify', 'Platformer', 'Doomberg']) {
		await expect(options.filter({ hasText: text })).toHaveCount(1);
	}
	await options.filter({ hasText: 'Platformer' }).click();
	await expect(lib.getByRole('combobox', { name: 'Add a source' })).toHaveValue('Platformer');
	await expect(lib.locator('.ps-preview')).toContainText('Platformer');
	await expect(lib.locator('.ps-preview')).toContainText('https://platformer.news/feed');
	await expect(lib.getByRole('button', { name: 'Add source' })).toBeEnabled();
	await shot(page, 'sources-1440.png');
	await lib.getByRole('button', { name: 'Add source' }).click();
	await expect(lib.getByRole('status')).toContainText('Following Platformer');
});

test('adding and removing a synthetic plugin changes capabilities, catalog hints and preview with no code edit', async ({ page, request }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	const basePlugins = await (await request.get(`${FAKE_API}/v1/plugins`, { headers })).json();
	const synthetic = {
		id: 'ledger_wire',
		name: 'Ledger Wire',
		version: '1.0.0',
		timeout_s: 30,
		config_schema: {
			title: 'Ledger Wire',
			type: 'object',
			required: ['place'],
			properties: { place: { type: 'string', readOnly: true, title: 'City', description: 'A city to follow.' } }
		}
	};
	const setPlugins = await request.post(`${FAKE_API}/__plugins`, { headers, data: { plugins: [...basePlugins, synthetic] } });
	expect(setPlugins.ok()).toBeTruthy();
	await page.goto(`/papers/${PROFILE}/settings`);
	const quick = page.getByRole('region', { name: 'Quick add a source' });
	await expect(quick.getByRole('link', { name: '@Ledger Wire' })).toBeVisible();
	await quick.getByRole('link', { name: '@Ledger Wire' }).click();
	const input = quick.getByRole('combobox', { name: 'Add a source' });
	await expect(input).toHaveValue('@Ledger Wire ');
	await input.type('Madison');
	await expect(quick.locator('.ps-preview')).toContainText('Ledger Wire');
	await expect(quick.locator('.ps-preview')).toContainText('Madison');
	const setupRequest = page.waitForRequest((request) => request.url().includes('?/setupSource') && request.method() === 'POST');
	await quick.getByRole('button', { name: 'Try adding' }).click();
	const body = (await setupRequest).postData() ?? '';
	expect(body).toContain('ledger_wire');
	expect(body).toContain('Madison');

	const removed = await request.post(`${FAKE_API}/__plugins`, { headers, data: { reset: true } });
	expect(removed.ok()).toBeTruthy();
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByRole('region', { name: 'Quick add a source' }).getByRole('link', { name: '@Ledger Wire' })).toHaveCount(0);

	const withoutSubstack = basePlugins.filter((plugin: { id: string }) => plugin.id !== 'substack');
	await request.post(`${FAKE_API}/__plugins`, { headers, data: { plugins: withoutSubstack } });
	await page.goto(`/papers/${PROFILE}/settings`);
	const second = page.getByRole('region', { name: 'Quick add a source' });
	await expect(second.getByRole('link', { name: '@Substack' })).toHaveCount(0);
	await second.getByRole('button', { name: /Catalog/ }).click();
	await expect(second.getByRole('option').filter({ hasText: 'Platformer' })).toHaveCount(0);
	await second.getByRole('combobox', { name: 'Add a source' }).fill('https://example.com/blog');
	await expect(second.locator('.ps-preview')).toContainText('We will try this address as a feed');
});

test('source auth derives key and login affordances, saves and clears without echo, and degrades when removed', async ({ page, request }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(`/papers/${PROFILE}/settings`);
	const quick = page.getByRole('region', { name: 'Quick add a source' });
	const subKey = quick.getByLabel('Optional key for Substack');
	await expect(subKey).toBeVisible();
	await subKey.focus();
	const subDialog = quick.getByRole('dialog', { name: 'Substack authentication' });
	await expect(subDialog).toBeVisible();
	await expect(subDialog).toContainText('Substack login (session cookie)');
	await expect(subDialog).toContainText(/paid posts/i);
	await expect(subDialog).toContainText('Optional key');
	await expect(subDialog).toContainText('Add the source first');
	await page.keyboard.press('Escape');
	await expect(subDialog).toBeHidden();
	await expect(subKey).toBeFocused();

	const login = quick.getByLabel('Connect Spotify');
	await expect(login).toBeVisible();
	await login.click();
	const loginDialog = quick.getByRole('dialog', { name: 'Spotify authentication' });
	await expect(loginDialog).toBeVisible();
	const connectForm = loginDialog.locator('form[action$="?/connectProvider"]');
	await expect(connectForm).toHaveCount(1);
	await expect(connectForm.locator('input[name="provider"]')).toHaveValue('spotify');
	await expect(loginDialog.getByRole('button', { name: 'Connect Spotify' })).toBeVisible();
	await page.keyboard.press('Escape');

	const basePlugins = await (await request.get(`${FAKE_API}/v1/plugins`, { headers })).json();
	const vault = {
		id: 'vault_source',
		name: 'Vault Source',
		version: '1.0.0',
		timeout_s: 30,
		config_schema: {
			title: 'Vault Source',
			type: 'object',
			required: ['url', 'access_token'],
			properties: {
				url: { type: 'string', format: 'uri', readOnly: true, title: 'URL' },
				access_token: { type: 'string', secret: true, title: 'Access token', description: 'Unlocks the private archive. Copy it from the account page.' }
			}
		}
	};
	await request.post(`${FAKE_API}/__plugins`, { headers, data: { plugins: [...basePlugins, vault] } });
	await page.goto(`/papers/${PROFILE}/settings`);
	const vaultKey = page.getByLabel('Required key for Vault Source');
	await expect(vaultKey).toBeVisible();
	await vaultKey.focus();
	const vaultDialog = page.getByRole('dialog', { name: 'Vault Source authentication' });
	await expect(vaultDialog).toBeVisible();
	await expect(vaultDialog).toContainText('Access token');
	await expect(vaultDialog).toContainText('Required key');
	await expect(vaultDialog).toContainText('Unlocks the private archive. Copy it from the account page.');
	await page.keyboard.press('Escape');
	await request.post(`${FAKE_API}/__plugins`, { headers, data: { reset: true } });
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByLabel('Required key for Vault Source')).toHaveCount(0);

	const feedPlugin = {
		id: 'test.feed',
		name: 'Test Feed',
		version: '1.0.0',
		timeout_s: 30,
		config_schema: {
			title: 'Test Feed',
			type: 'object',
			required: ['url', 'api_key'],
			properties: {
				url: { type: 'string', format: 'uri', readOnly: true, title: 'URL' },
				api_key: { type: 'string', secret: true, title: 'Reader key', description: 'Unlocks full text from this test feed.' }
			}
		}
	};
	await request.post(`${FAKE_API}/__plugins`, { headers, data: { plugins: [...basePlugins, feedPlugin] } });
	await page.goto(`/papers/${PROFILE}/settings?view=library`);
	const workspace = page.locator('.ps-source-workspace');
	const rowAuth = workspace.getByLabel('Required key for Test Feed').first();
	await expect(rowAuth).toBeVisible();
	await rowAuth.click();
	const rowDialog = workspace.getByRole('dialog', { name: 'Test Feed authentication' });
	await expect(rowDialog).toBeVisible();
	await expect(rowDialog).toContainText('Reader key');
	await expect(rowDialog).toContainText('Stored — we never show it again.');
	const keyInput = rowDialog.locator('input[type="password"]');
	await keyInput.fill('super-secret-token');
	await rowDialog.getByRole('button', { name: 'Update key' }).click();
	await expect(rowDialog.getByRole('status')).toContainText('Key saved. It is stored encrypted and never shown again.');
	await expect(keyInput).toHaveValue('');
	expect(await page.locator('body').innerText()).not.toContain('super-secret-token');
	const saved = await request.get(`${FAKE_API}/v1/sources/30000000-0000-4000-8000-000000000001/settings`, { headers });
	expect((await saved.json()).secrets.api_key.set).toBe(true);

	await rowDialog.getByRole('button', { name: 'Update key' }).click();
	await expect(rowDialog.getByRole('alert')).toContainText('Type a key first, or choose Clear.');
	await rowDialog.getByLabel('Clear the stored key').check();
	await rowDialog.getByRole('button', { name: 'Update key' }).click();
	await expect(rowDialog.getByRole('status')).toContainText('Key cleared.');
	await expect(rowDialog).toContainText('Not stored yet.');
	const cleared = await request.get(`${FAKE_API}/v1/sources/30000000-0000-4000-8000-000000000001/settings`, { headers });
	expect((await cleared.json()).secrets.api_key.set).toBe(false);
	await page.keyboard.press('Escape');
	await expect(rowDialog).toBeHidden();
	await expect(rowAuth).toBeFocused();
	await shot(page, 'source-auth-1440.png');
});

test('phone cabinet, focus, reduced motion, print and touch targets hold up', async ({ page }) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.locator('.app')).toHaveAttribute('data-hydrated', 'true');
	const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
	expect(overflow).toBeLessThanOrEqual(0);
	await shot(page, 'paper-390.png');

	const toggle = page.getByRole('button', { name: 'Cabinet' });
	await expect(toggle).toBeVisible();
	await toggle.click();
	const cabinet = page.locator('#cabinet');
	await expect(cabinet).toBeVisible();
	await expect(cabinet).toHaveClass(/open/);
	const focusedInside = await page.evaluate(() => document.activeElement?.closest('#cabinet') !== null);
	expect(focusedInside).toBeTruthy();
	await shot(page, 'cabinet-390.png', false);
	await page.keyboard.press('Escape');
	await expect(cabinet).not.toHaveClass(/open/);
	await expect(toggle).toBeFocused();

	await page.keyboard.press('Tab');
	const outline = await page.evaluate(() => {
		const active = document.activeElement;
		if (!active) return null;
		const style = getComputedStyle(active);
		return { outline: style.outlineStyle, width: parseFloat(style.outlineWidth), color: style.outlineColor };
	});
	expect(outline?.outline).not.toBe('none');
	expect(outline?.width ?? 0).toBeGreaterThanOrEqual(2);

	const durations = await page.evaluate(() => ['.ps-btn', '.ps-lens-btn', '.ps-savebar', '.ps-cabinet'].map((selector) => {
		const element = document.querySelector(selector);
		return element ? getComputedStyle(element).transitionDuration : '';
	}));
	for (const value of durations) {
		for (const part of value.split(',')) expect(parseFloat(part)).toBe(0);
	}

	const small = await page.evaluate(() => {
		const out: { label: string; width: number; height: number }[] = [];
		for (const element of document.querySelectorAll('.ps-root a[href], .ps-root button, .ps-root input:not([type="checkbox"]):not([type="radio"]), .ps-root select, .ps-root summary, .ps-days label')) {
			if (!(element instanceof HTMLElement)) continue;
			if (element.closest('[hidden]')) continue;
			const style = getComputedStyle(element);
			if (style.display === 'none' || style.visibility === 'hidden') continue;
			const rect = element.getBoundingClientRect();
			if (rect.width === 0 || rect.height === 0 || rect.bottom < 0 || rect.top > innerHeight) continue;
			if (rect.width < 32 || rect.height < 32) {
				out.push({ label: (element.getAttribute('aria-label') || element.textContent || element.tagName).trim().slice(0, 40), width: Math.round(rect.width), height: Math.round(rect.height) });
			}
		}
		return out;
	});
	expect(small, JSON.stringify(small.slice(0, 10))).toEqual([]);

	await page.emulateMedia({ media: 'print' });
	const printHidden = await page.evaluate(() => {
		const selectors = ['.ps-topbar', '.ps-cabinet', '.ps-savebar', '.ps-quick'];
		return selectors.every((selector) => {
			const element = document.querySelector(selector);
			return !element || getComputedStyle(element).display === 'none';
		});
	});
	expect(printHidden).toBeTruthy();
	await page.emulateMedia({ media: null });
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('the quick add form adds from the live catalog with a plain post', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/settings`);
		const quick = page.getByRole('region', { name: 'Quick add a source' });
		await expect(quick.getByRole('form')).toHaveAttribute('action', `/papers/${PROFILE}/settings?/addSource`);
		await quick.getByRole('combobox', { name: 'Add a source' }).fill('Platformer');
		await quick.getByRole('button', { name: 'Add source' }).click();
		await expect(page.getByRole('region', { name: 'Quick add a source' })).toContainText(/Following Platformer|Already following Platformer/);
		await expect(page.getByRole('button', { name: 'Save changes' })).toBeVisible();
	});

	test('the auth key popover opens natively with real metadata and no secrets', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/settings`);
		const quick = page.getByRole('region', { name: 'Quick add a source' });
		const key = quick.getByLabel('Optional key for Substack');
		await expect(key).toBeVisible();
		await key.click();
		const dialog = quick.getByRole('dialog', { name: 'Substack authentication' });
		await expect(dialog).toBeVisible();
		await expect(dialog).toContainText('Optional key');
		await expect(dialog).toContainText(/paid posts/i);
	});
});
