   
                                                                        
                                                                        
                                                                        
                                                                        
                                                     
   
import { expect, test } from '@playwright/test';
import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';

const PROFILE = '00000000-0000-4000-8000-00000000000b';
const SETTINGS = `/papers/${PROFILE}/settings`;
const DEVICE_KEY = `paper-settings-device:v1:${PROFILE}`;
const LONG_MARGIN = '#row-30000000-0000-4000-8000-000000000001';
const HARBOUR = '30000000-0000-4000-8000-000000000003';

async function reset(page: import('@playwright/test').Page) {
	const res = await page.request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(res.ok()).toBeTruthy();
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
}

async function goto(page: import('@playwright/test').Page, query = 'hour=11') {
	await page.goto(`${SETTINGS}?${query}`);
	await expect(page.locator('.ps-root')).toBeVisible();
}

async function seedRules(
	page: import('@playwright/test').Page,
	rules: unknown[]
) {
	await page.addInitScript(([key, value]) => {
		localStorage.setItem(key, value);
	}, [DEVICE_KEY, JSON.stringify({
		clothByTop: {}, rules, later: {}, ap: 'auto', pal: 'aizome', text: 'm', collapsed: false
	})]);
}

test('following list: keyboard move to a section, toast, undo', async ({ page }) => {
	const errors: string[] = [];
	page.on('pageerror', (e) => errors.push(e.message));
	await reset(page);
	await goto(page);
	await page.locator('#list').focus();
	await page.keyboard.press('ArrowUp');                                                      
	await page.keyboard.press('m');
	await page.keyboard.type('World');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('Moved');
	await expect(page.locator('.toast')).toContainText('World');
	const row = page.locator('.row', { hasText: 'Field Notes Weekly' });
	await expect(row).toContainText('World');
	await page.keyboard.press('Control+z');
	await expect(page.locator('.toast', { hasText: 'Undid: Moved' })).toBeVisible();
	await expect(row).toContainText('Science');
	expect(errors).toEqual([]);
});

test('following list: drag a row onto a tree section', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.dragAndDrop('#row-30000000-0000-4000-8000-000000000009', '[data-desk="world"]');
	await expect(page.locator('.toast')).toContainText('World');
	await page.locator('[data-desk="world"]').first().click();
	await expect(page.locator('.row', { hasText: 'Slow Harbour' })).toBeVisible();
});

test('add: suggest rule pins the section at add-time with its reason', async ({ page }) => {
	await reset(page);
	await seedRules(page, [{
		id: 'r-suggest', sectionId: 'science', mode: 'suggest', enabled: true,
		conditions: [{ field: 'label', op: 'contains', value: 'local' }]
	}]);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Harbour');
	await page.locator('.found button', { hasText: 'Harbour Watch' }).click();
	await expect(page.locator('.dest-h', { hasText: 'Suggested for this source' })).toBeVisible();
	await expect(page.locator('.cmd')).toContainText('local');
	await page.getByRole('button', { name: 'Follow in After Hours' }).click();
	await expect(page.locator('.toast')).toContainText('Harbour Watch in After Hours');
	await goto(page, 'hour=11&desk=science');
	await expect(page.locator('.row', { hasText: 'Harbour Watch' })).toBeVisible();
});

test('add: auto rule files immediately, no picker stop', async ({ page }) => {
	await reset(page);
	await seedRules(page, [{
		id: 'r-auto', sectionId: 'science', mode: 'auto', enabled: true,
		conditions: [{ field: 'label', op: 'contains', value: 'local' }]
	}]);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Harbour');
	await page.locator('.found button', { hasText: 'Harbour Watch' }).click();
	await expect(page.locator('.toast')).toContainText('by rule');
	await expect(page.locator('.cmd')).toHaveCount(0);
	await goto(page, 'hour=11&desk=science');
	await expect(page.locator('.row', { hasText: 'Harbour Watch' })).toBeVisible();
});

test('add: already-following candidate says so and offers Show', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.keyboard.press('Control+k');
	await page.keyboard.type('Long Margin');
	await page.locator('.found button', { hasText: 'The Long Margin' }).click();
	await expect(page.locator('.cmd')).toContainText('Already following in After Hours');
	await page.getByRole('button', { name: 'Show' }).click();
	await expect(page.locator('.slip')).toBeVisible();
});

test('section settings: smart rule + colour persist across reload', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=science');
	await expect(page.getByRole('button', { name: 'Settings for Science' })).toBeVisible();
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toBeVisible();
	await page.getByLabel('Condition 1 field').selectOption('kind');
	await page.getByLabel('Condition 1 match').selectOption('is');
	await page.getByLabel('Condition 1 value').fill('article');
	await page.getByRole('button', { name: 'Add rule' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toContainText('Kind is article');
	await page.keyboard.press('Escape');
	await goto(page, 'hour=11&desk=science');
	await page.getByRole('button', { name: 'Settings for Science' }).click();
	await expect(page.getByRole('dialog', { name: 'Science settings' })).toContainText('Kind is article');
	                                                                  
	await page.getByRole('button', { name: 'teal' }).click();
	await page.keyboard.press('Escape');
	const bandStyle = await page.locator('.band').getAttribute('style');
	expect(bandStyle).toContain('--k-teal');
});

test('delivery: ISO Sunday converts, save persists, empty days block save', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&tab=delivery');
	const sunday = page.locator('[data-day="0"]');
	                                                                       
	await expect(sunday).toHaveAttribute('aria-pressed', 'false');
	await sunday.click();
	await expect(page.locator('.savebar')).toBeVisible();
	await expect(page.locator('.nextline')).toContainText('unsaved changes');
	await page.locator('.savebar').getByRole('button', { name: 'Save', exact: true }).click();
	await expect(page.locator('#pane-settings')).toContainText('Saved.');
	await goto(page, 'hour=11&tab=delivery');
	                                                               
	await expect(page.locator('[data-day="0"]')).toHaveAttribute('aria-pressed', 'true');
	                                         
	for (const day of [0, 1, 2, 3, 4, 5, 6]) {
		const house = page.locator(`[data-day="${day}"]`);
		if ((await house.getAttribute('aria-pressed')) === 'true') await house.click();
	}
	await expect(page.locator('.savebar').getByRole('button', { name: 'Save', exact: true })).toBeDisabled();
	await expect(page.locator('.nextcard')).toContainText('No paper will be prepared');
});

test('appearance: light, palette and text size are device-only and persist', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&tab=reading');
	await page.getByRole('radio', { name: /Night/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-theme', 'night');
	await page.getByRole('radio', { name: /Falcon/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-palette', 'falcon');
	await page.getByRole('radio', { name: /Largest/ }).click();
	await expect(page.locator('.ps-root')).toHaveAttribute('data-text', 'xl');
	await page.reload();
	await goto(page, 'hour=11&tab=reading');
	await expect(page.locator('.ps-root')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.ps-root')).toHaveAttribute('data-palette', 'falcon');
});

test('bulk: select all, essential as one undoable act', async ({ page }) => {
	await reset(page);
	await goto(page);
	await page.locator('#selall').click();
	await expect(page.locator('.bulk')).toContainText('8 selected');
	await page.locator('.bulk').getByRole('button', { name: /Essential/ }).click();
	await expect(page.locator(`${LONG_MARGIN} .ribbon`)).toHaveCount(1);
	await page.keyboard.press('Control+z');
	await expect(page.locator('.toast', { hasText: 'Undid: Made 8 Essential' })).toBeVisible();
	await expect(page.locator(`${LONG_MARGIN} .ribbon`)).toHaveCount(0);
});

test('phone: kebab menu moves a source without drag', async ({ browser }) => {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		hasTouch: true,
		isMobile: true
	});
	const page = await ctx.newPage();
	await reset(page);
	await goto(page);
	await page.waitForLoadState('networkidle');                                    
	const id = '30000000-0000-4000-8000-000000000009';                
	await page.tap(`#row-${id} .kebab`);
	await page.tap('text=Move…');
	await page.keyboard.type('World');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('World');
	await ctx.close();
});

test('no horizontal overflow at 320/390/1440, every tab, text xl', async ({ page }) => {
	await reset(page);
	for (const w of [320, 390, 1440]) {
		for (const tab of ['following', 'settings']) {
			await page.setViewportSize({ width: w, height: 800 });
			await goto(page, `hour=11&text=xl&tab=${tab}`);
			const rootOverflow = await page.evaluate(() => {
				const root = document.querySelector('.ps-root') as HTMLElement;
				return root ? root.scrollWidth - root.clientWidth : -1;
			});
			expect(rootOverflow, `${w}px ${tab}`).toBeLessThanOrEqual(1);
		}
	}
});

test('reduced motion removes transitions', async ({ page }) => {
	await reset(page);
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await goto(page);
	const d = await page.locator('.row').first().evaluate((el) => getComputedStyle(el).transitionDuration);
	expect(parseFloat(d)).toBeLessThan(0.001);
});

test('contrast: every palette x day/night keeps text pairs >= 4.5', async ({ page }) => {
	await reset(page);
	const pairs: [string, string, number][] = [
		['--ink', '--sheet', 4.5], ['--soft', '--sheet', 4.5], ['--muted', '--sheet', 4.5],
		['--muted', '--sheet2', 4.5], ['--on-desk', '--desk', 4.5], ['--on-desk-2', '--desk', 4.5],
		['--brick', '--sheet', 4.5], ['--on-brick', '--brick', 4.5], ['--teal', '--sheet', 4.5]
	];
	for (const pal of ['aizome', 'home', 'hojicha', 'sencha', 'falcon']) {
		for (const hour of ['11', '22']) {
			await goto(page, `pal=${pal}&hour=${hour}`);
			const ratios = await page.evaluate((pairs) => {
				const cv = document.createElement('canvas');
				cv.width = cv.height = 1;
				const g = cv.getContext('2d', { willReadFrequently: true })!;
				const px = (v: string) => {
					g.clearRect(0, 0, 1, 1);
					g.fillStyle = '#000';
					g.fillStyle = v;
					g.fillRect(0, 0, 1, 1);
					return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3);
				};
				const root = document.querySelector('.ps-root') as HTMLElement;
				const res = (name: string) => {
					const el = document.createElement('i');
					el.style.color = `var(${name})`;
					root.appendChild(el);
					const c = getComputedStyle(el).color;
					el.remove();
					return c;
				};
				const L = (c: number[]) => {
					const f = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
					return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2];
				};
				const cr = (a: number[], b: number[]) => {
					const x = L(a), y = L(b);
					return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
				};
				const out: Record<string, number> = {};
				for (const [a, b] of pairs) out[`${a} on ${b}`] = +cr(px(res(a)), px(res(b))).toFixed(2);
				return out;
			}, pairs);
			for (const [name, min] of pairs.map(([a, b, m]): [string, number] => [`${a} on ${b}`, m])) {
				expect(ratios[name], `${pal} hour=${hour} ${name}`).toBeGreaterThanOrEqual(min);
			}
		}
	}
});

test('device sub-section: create, file into it, persist, delete', async ({ page }) => {
	await reset(page);
	await goto(page, 'hour=11&desk=news');
	await page.getByRole('button', { name: 'Settings for News' }).click();
	await expect(page.getByRole('dialog', { name: 'News settings' })).toBeVisible();
	await page.getByLabel('New sub-section name').fill('Blockbusters');
	await page.getByRole('button', { name: 'Add sub-section' }).click();
	await expect(page.getByRole('dialog', { name: 'News settings' })).toContainText('Blockbusters');
	const subId = await page.locator('.desk.lv1', { hasText: 'Blockbusters' }).getAttribute('data-desk');
	expect(subId).toBeTruthy();
	await page.keyboard.press('Escape');
	                                                                       
	await goto(page, 'hour=11');
	await page.locator('#list').focus();
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('m');
	await page.keyboard.type('Blockbusters');
	await page.keyboard.press('Enter');
	await expect(page.locator('.toast')).toContainText('Blockbusters');
	await page.waitForTimeout(600);                                             
	await goto(page, `hour=11&desk=${subId}`);
	await expect(page.locator('.crumbs')).toHaveText('Blockbusters');
	await expect(page.locator('.row')).toHaveCount(1);
	                                         
	await goto(page, `hour=11&desk=${subId}`);
	await expect(page.locator('.row')).toHaveCount(1);
	                                                                       
	await page.getByRole('button', { name: 'Settings for Blockbusters' }).click();
	await expect(page.getByRole('dialog', { name: 'Blockbusters settings' })).toContainText('prints here');
	await page.getByRole('button', { name: 'Delete sub-section' }).click();
	await expect(page.locator('.crumbs')).toHaveText('News');
});

test('scale: 3,000 sources render a window, not 3,000 nodes', async ({ page }) => {
	const res = await page.request.post(`${FAKE_API}/__seed-scale?count=3000`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	expect(res.ok()).toBeTruthy();
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await goto(page);
	await expect(page.locator('.band')).toContainText('3,000');
	const rows = await page.locator('.row').count();
	expect(rows).toBeLessThan(80);
	await page.waitForLoadState('networkidle');
	                                                                     
	                                            
	await page.locator('#q').fill('Scale Source 299');
	for (let attempt = 0; attempt < 4; attempt++) {
		if ((await page.locator('#q').inputValue()) === 'Scale Source 299') break;
		await page.waitForTimeout(400);
		await page.locator('#q').fill('Scale Source 299');
	}
	                                                                   
	                                                                       
	await expect(page.locator('.row', { hasText: 'Scale Source 0299' })).toBeVisible();
	await expect(page.locator('.band')).toContainText('13 of 3,000');
	expect(await page.locator('.row').count()).toBeLessThan(80);
	await page.request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
});
