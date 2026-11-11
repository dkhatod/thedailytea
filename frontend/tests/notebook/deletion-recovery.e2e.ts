import { expect, test } from '@playwright/test';
import { FAKE_API, resetFakeApi, session, sessionFor, useSession } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('blocked storage prevents deletion and explains why', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Keep safe' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.addInitScript(() => {
		const setItem = Storage.prototype.setItem;
		Storage.prototype.setItem = function (key, value) {
			if (key.startsWith('dailytea.note-delete.v1:')) throw new Error('storage blocked');
			return setItem.call(this, key, value);
		};
	});
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
	await page.getByRole('button', { name: 'Delete note', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'Cannot safely delete notes' })).toBeVisible();
	await expect(page.getByLabel('Note title')).toHaveValue('Keep safe');
	expect((await request.get(`${FAKE_API}/v1/notes/${note.id}`, { headers })).status()).toBe(200);
});

test('an account switch does not clear another account’s pending deletion', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Account A note' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.context().addCookies([{ name: 'tdt_session', value: 'switched-b', url: baseURL! }]);
	await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
	await page.getByRole('button', { name: 'Delete note', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'Sign back in to the account' })).toBeVisible();
	expect((await request.get(`${FAKE_API}/v1/notes/${note.id}`, { headers })).status()).toBe(200);
	const outboxSize = await page.evaluate(() => Object.keys(localStorage).filter((key) => key.startsWith('dailytea.note-delete.v1:')).length);
	expect(outboxSize).toBe(1);
});

test('pending deletion resumes when account identity becomes available', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Recover later' } });
	const note = await created.json();
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { headers, data: { get: 503 } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.addInitScript((id) => localStorage.setItem(`dailytea.note-delete.v1:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa:${id}`, '1'), note.id);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { headers, data: { get: 200 } });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Retry appearance', exact: true }).click();
	await expect.poll(async () => (await request.get(`${FAKE_API}/v1/notes/${note.id}`, { headers })).status()).toBe(404);
});

test('a failed deletion survives reload and retries', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Remove safely' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.route('**/api/notes/*', async (route) => {
		if (route.request().method() === 'DELETE') await route.fulfill({ status: 503 });
		else await route.continue();
	});
	await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
	await page.getByRole('button', { name: 'Delete note', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'Could not finish deleting' })).toBeVisible();
	expect((await request.get(`${FAKE_API}/v1/notes/${note.id}`, { headers })).status()).toBe(200);
	await page.unrouteAll({ behavior: 'wait' });
	await page.reload({ waitUntil: 'networkidle' });
	await expect.poll(async () => (await request.get(`${FAKE_API}/v1/notes/${note.id}`, { headers })).status()).toBe(404);
	await expect(page.getByRole('button', { name: 'Open Remove safely' })).toHaveCount(0);
});
