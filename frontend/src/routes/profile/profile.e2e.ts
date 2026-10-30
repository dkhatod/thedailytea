import { expect, test } from '@playwright/test';

// Real SvelteKit loads/actions against the shared fake API, never mocked page data.
test.beforeEach(async ({ context }, testInfo) => {
	await context.addCookies([{ name: 'tdt_session', value: `profile-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`, domain: 'localhost', path: '/' }]);
});

test('profile details and password actions @smoke', async ({ page }) => {
	const response = await page.goto('/profile');
	expect(response?.headers()['cache-control']).toBe('private, no-store');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Username', { exact: true }).fill('taken');
	await page.getByRole('button', { name: 'Save details' }).click();
	await expect(page.getByRole('alert')).toContainText('That username is taken');
	await page.getByLabel('Username', { exact: true }).fill('new_reader');
	await page.getByLabel('Timezone', { exact: true }).fill('Europe/London');
	await page.getByRole('button', { name: 'Save details' }).click();
	await expect(page.getByRole('status')).toHaveText('Account details saved.');
	await page.reload();
	await expect(page.getByLabel('Username', { exact: true })).toHaveValue('new_reader');
	await expect(page.getByLabel('Timezone', { exact: true })).toHaveValue('Europe/London');
	await page.getByLabel('Current password', { exact: true }).fill('wrong-password');
	await page.getByLabel('New password', { exact: true }).fill('new-password-value');
	await page.getByLabel('Confirm new password').fill('new-password-value');
	await page.getByRole('button', { name: 'Change password', exact: true }).click();
	await expect(page.getByRole('alert')).toHaveText('Your current password is not correct.');
	await expect(page).toHaveURL('/profile');
	await page.getByLabel('Current password', { exact: true }).fill('old-password-value');
	await page.getByLabel('New password', { exact: true }).fill('new-password-value');
	await page.getByLabel('Confirm new password').fill('new-password-value');
	await page.getByRole('button', { name: 'Change password', exact: true }).click();
	await expect(page.getByRole('status')).toContainText('Password changed.');
	await expect(page.getByLabel('Current password', { exact: true })).toHaveValue('');
});

test('converts and resizes JPEG in browser, replaces and removes private avatar', async ({ page }) => {
	await page.goto('/profile');
	// Wait for hydration before submitting a non-PNG file.
	await page.waitForLoadState('networkidle');
	const jpeg = await page.evaluate(() => {
		const canvas = document.createElement('canvas');
		canvas.width = 1400; canvas.height = 700;
		canvas.getContext('2d')!.fillRect(0, 0, 1400, 700);
		return canvas.toDataURL('image/jpeg').split(',')[1];
	});
	let previousAvatarSrc: string | null = null;
	for (let version = 0; version < 2; version++) {
		await page.getByLabel('Upload or replace picture').setInputFiles({ name: 'photo.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(jpeg, 'base64') });
		await page.getByRole('button', { name: 'Save picture' }).click();
		await expect(page.getByRole('button', { name: 'Save picture' })).toBeEnabled();
		await expect(page.getByRole('status')).toHaveText('Profile picture saved.');
		const avatar = page.getByRole('img', { name: 'Your avatar' });
		await expect(avatar).toBeVisible();
		const avatarSrc = await avatar.getAttribute('src');
		if (version > 0) expect(avatarSrc).not.toBe(previousAvatarSrc);
		previousAvatarSrc = avatarSrc;
		await expect.poll(() => avatar.evaluate((img) => (img as HTMLImageElement).naturalWidth)).toBe(1024);
		const response = await page.request.get(await avatar.getAttribute('src') as string);
		expect(response.headers()['cache-control']).toBe('private, no-store');
		expect((await response.body()).subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');
	}
	await page.getByRole('button', { name: 'Remove picture' }).click();
	await expect(page.getByRole('status')).toHaveText('Profile picture removed.');
	await expect(page.getByRole('img', { name: 'Your avatar' })).toHaveCount(0);
});

test('native profile form saves without JavaScript', async ({ browser }) => {
	const context = await browser.newContext({ javaScriptEnabled: false });
	await context.addCookies([{ name: 'tdt_session', value: 'profile-native', domain: 'localhost', path: '/' }]);
	const page = await context.newPage();
	try {
		await page.goto('/profile');
		await page.getByLabel('Username', { exact: true }).fill('native_reader');
		await page.getByRole('button', { name: 'Save details' }).click();
		await expect(page.getByRole('status')).toHaveText('Account details saved.');
		await expect(page.getByLabel('Username', { exact: true })).toHaveValue('native_reader');
	} finally { await context.close(); }
});

test('rejects cross-origin multipart profile mutations', async ({ page }) => {
	const response = await page.request.post('/profile?/account', { headers: { origin: 'https://evil.example' }, multipart: { username: 'intruder', timezone: 'UTC' } });
	expect(response.status()).toBe(403);
});
