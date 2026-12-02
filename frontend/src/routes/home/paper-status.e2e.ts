import { expect, test, type BrowserContext } from '@playwright/test';
import { skipEntrance } from './homepage-support';

// TASK-U0004: the fake API reads the scenario from the session cookie.
async function asScenario(context: BrowserContext, scenario: string) {
	await context.addCookies([
		{ name: 'tdt_session', value: `status-${scenario}`, url: 'http://localhost:4173' }
	]);
}

const cases = [
	{ scenario: 'running_late', headline: 'Your paper is running late', body: /still being put together/ },
	{ scenario: 'press_stopped', headline: 'The press is stopped', body: /won't be reprinted/ },
	{ scenario: 'edition_failed', headline: "This edition couldn't be printed", body: /can generate one now/ },
	{ scenario: 'unavailable', headline: "We can't print this paper right now", body: /Reference: dead:42\./ }
];

for (const { scenario, headline, body } of cases) {
	test(`home says why the paper is late: ${scenario}`, async ({ context, page }) => {
		await asScenario(context, scenario);
		await page.goto('/home');
		await skipEntrance(page);
		const status = page.getByTestId('paper-status');
		await expect(status).toHaveAttribute('data-status', scenario);
		await expect(status.getByRole('heading', { name: headline })).toBeVisible();
		await expect(status).toContainText(body);
		// The latest edition is still on the shelf beneath the message.
		await expect(page.getByRole('link', { name: /Settle in and read/ })).toBeVisible();
	});
}

test('edition_failed links to generating a paper now', async ({ context, page }) => {
	await asScenario(context, 'edition_failed');
	await page.goto('/home');
	await skipEntrance(page);
	await expect(
		page.getByTestId('paper-status').getByRole('link', { name: /Generate my paper/ })
	).toHaveAttribute('href', '/sources');
});

test('a paper on track shows no status', async ({ context, page }) => {
	await asScenario(context, 'none');
	await page.goto('/home');
	await skipEntrance(page);
	await expect(page.getByRole('link', { name: /Settle in and read/ })).toBeVisible();
	await expect(page.getByTestId('paper-status')).toHaveCount(0);
	await expect(page.getByTestId('late-note')).toHaveCount(0);
});

test('a catch-up edition says it was printed late', async ({ context, page }) => {
	await asScenario(context, 'catchup');
	await page.goto('/home');
	await skipEntrance(page);
	await expect(page.getByTestId('paper-status')).toHaveCount(0);
	await expect(page.getByTestId('late-note')).toContainText(/^Late edition: printed at .+, later than scheduled\.$/);
});
