import { expect, test } from '@playwright/test';

const properties = (page: import('@playwright/test').Page) => page.locator('details.note-properties');

async function open(page: import('@playwright/test').Page) {
 await page.goto('/studies/notebook');
 const reader = page.getByRole('dialog', { name: 'Attention needs an ending' });
 if (await reader.isVisible()) await reader.getByRole('button', { name: 'Notebook', exact: true }).click();
 const createSource = page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true });
 if (await createSource.isVisible()) await createSource.click();
 await expect(properties(page)).toBeVisible();
 if (!(await properties(page).getAttribute('open') !== null)) await properties(page).getByText('Properties', { exact: true }).click();
}

test('study properties edit per-note fields and search the two source fixtures', async ({ page }) => {
 await open(page);
 await expect(properties(page).locator('.custom-property')).toHaveCount(0);
 await properties(page).getByRole('textbox', { name: 'Tags', exact: true }).fill('attention');
 await properties(page).getByRole('textbox', { name: 'Tags', exact: true }).press('Enter');
 await expect(properties(page).getByRole('button', { name: 'Remove attention', exact: true })).toBeVisible();
 await properties(page).getByRole('button', { name: 'Add property' }).click();
 const row = properties(page).locator('.custom-property').last();
 await row.getByRole('textbox', { name: 'Property name', exact: true }).fill('Score');
 await row.getByRole('textbox', { name: 'Property name', exact: true }).press('Tab');
 await row.getByLabel('Value for Score', { exact: true }).fill('Keep this text');
 await row.getByLabel('Value for Score', { exact: true }).press('Tab');
 await row.getByLabel('Type for Score', { exact: true }).selectOption('number');
 await expect(properties(page).getByRole('alert')).toContainText('without losing its value');
 await expect(row.getByLabel('Value for Score', { exact: true })).toHaveValue('Keep this text');
 await expect(row.getByLabel('Type for Score', { exact: true })).toHaveValue('text');
 const findSource = properties(page).getByRole('textbox', { name: 'Find a source', exact: true });
 await findSource.fill('Field Notes');
 const result = properties(page).getByRole('button', { name: 'The long way home Field Notes', exact: true });
 await expect(result).toBeVisible();
 await findSource.press('ArrowDown');
 await result.press('Enter');
 await expect(properties(page).getByRole('button', { name: 'Remove source The long way home', exact: true })).toBeVisible();
 await properties(page).getByRole('button', { name: 'Remove source The long way home', exact: true }).click();
 await expect(properties(page).getByRole('button', { name: 'Remove source The long way home', exact: true })).toHaveCount(0);
 await findSource.focus();
 await findSource.press('Escape');
 await expect(properties(page).getByRole('list', { name: 'Source results' })).toHaveCount(0);
 await row.getByRole('button', { name: 'Remove property Score', exact: true }).click();
 await expect(properties(page).getByLabel('Value for Score', { exact: true })).toHaveCount(0);
});
