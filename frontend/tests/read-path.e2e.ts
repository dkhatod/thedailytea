import { expect, test } from '@playwright/test';

/**
 * read-path-1 browser smoke: the first frame is the paper, the HTML and plan are
 * cached/conditional, and the curated open path preloads its plan and speculates
 * for one neighbour only.
 */
const PLACED = '/papers/placed/editions/45';
const CURATED = '/papers/00000000-0000-4000-8000-000000000001/editions/3';
const PLAN = '/api/editions/10000000-0000-4000-8000-000000000003/plan/a4';

test('the SSR paper is visible without JavaScript (read-path-1 @smoke)', async ({
	page,
	baseURL
}) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.route('**/_app/immutable/**/*.js', (route) => route.abort());
	await page.goto(PLACED, { waitUntil: 'domcontentloaded' });

	const paper = page.locator('.edition-fallback .desk');
	await expect(paper).toBeVisible();
	await expect(paper).toContainText('Daily Tea');
});

test('the edition HTML is gzipped, private-cached and answers 304 (read-path-1)', async ({
	request
}) => {
	const headers = { cookie: 'tdt_session=x', 'accept-encoding': 'gzip' };
	const response = await request.get(PLACED, { headers });
	expect(response.status()).toBe(200);
	const sent = response.headers();
	expect(sent['content-encoding']).toBe('gzip');
	expect(sent['cache-control']).toContain('private');
	expect(sent['vary']?.toLowerCase()).toContain('accept-encoding');
	expect(sent['etag']).toBeTruthy();

	const conditional = await request.get(PLACED, {
		headers: { ...headers, 'if-none-match': sent['etag'] }
	});
	expect(conditional.status()).toBe(304);
});

test('the curated open preloads its plan once and speculates for one neighbour (read-path-1)', async ({
	page,
	baseURL
}) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: baseURL! }]);
	const planRequests: string[] = [];
	page.on('request', (request) => {
		if (request.url().includes('/plan/a4')) planRequests.push(request.url());
	});
	await page.goto(CURATED, { waitUntil: 'networkidle' });
	await expect(page.locator('.curated-sheet .curated-page[data-page="1"]').first()).toBeVisible();

	// The reader draws one slice per page; the first request is the head preload's URL,
	// reused rather than fetched a second time, and no slice is fetched twice.
	const asked = planRequests.map((url) => new URL(url).searchParams.get('page'));
	expect(asked[0], 'the first slice is the preloaded one').toBe('1');
	const first = new URL(planRequests[0]);
	expect(first.pathname + first.search).toBe(`${PLAN}?page=1`);
	expect(
		asked.filter((page) => page === '1'),
		'the preload is reused, not fetched twice'
	).toHaveLength(1);
	expect(new Set(planRequests).size, 'each slice is fetched once').toBe(planRequests.length);
	expect(await page.locator('link[rel="preload"][as="fetch"]').getAttribute('href')).toBe(`${PLAN}?page=1`);

	const rules = JSON.parse(
		(await page.locator('script[type="speculationrules"]').textContent()) ?? '{}'
	) as { prefetch?: { urls: string[]; eagerness: string }[]; prerender?: unknown };
	expect(rules.prerender).toBeUndefined();
	expect(rules.prefetch).toEqual([
		{
			urls: ['/papers/00000000-0000-4000-8000-000000000001/editions/2'],
			eagerness: 'moderate'
		}
	]);
});
