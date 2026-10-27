import { expect, test } from '@playwright/test';

async function create(page: import('@playwright/test').Page) {
 await page.goto('/studies/notebook');
 await page.getByRole('button', { name: 'Notebook', exact: true }).click();
 await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
}
for (const duplicate of ['A stopping point', 'a stopping point']) {
 test(`introducing duplicate ${duplicate} preserves existing and newly picked connections`, async ({ page }) => {
  await create(page);
  const title = page.getByRole('textbox', { name: 'Note title', exact: true });
  await title.fill(duplicate); await title.press('Enter');
  await page.getByRole('textbox', { name: 'Markdown note', exact: true }).fill('Connect [[stopping');
  await page.getByRole('button', { name: 'Link A stopping point', exact: true }).click();
  const body = await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!).notes.find((n: {id:string}) => n.id === 'source-attention').body);
  expect(body).toContain('[[id:stop|A stopping point]]');
  await page.getByRole('button', { name: 'Open Walking makes room for thought', exact: true }).click();
  await page.getByRole('button', { name: 'Read note', exact: true }).click();
  await expect(page.locator('.writing-panel .note-prose').getByRole('link', { name: 'A stopping point', exact: true })).toHaveAttribute('href', '#note-stop');
 });
}

test('annotation Undo restores original identity and all affected notes’ kept references', async ({ page }) => {
 await create(page);
 await page.getByRole('button', { name: 'Pin for this note', exact: true }).nth(1).click();
 await page.locator('.note-bar').getByRole('button', { name: 'New note', exact: true }).click();
 await page.locator('details.note-properties > summary').click();
 await page.getByRole('textbox', { name: 'Find a source', exact: true }).fill('Attention needs an ending');
 await page.locator('.source-result').click();
 await page.getByRole('button', { name: 'Pin for this note', exact: true }).nth(1).click();
 const keptBy = () => page.evaluate(() => JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!).notes.filter((n: {kept:string[]}) => n.kept.includes('mark-fragments')).map((n: {id:string}) => n.id));
 const before = await keptBy(); expect(before).toHaveLength(2);
 await page.getByRole('button', { name: '← Read article', exact: true }).click();
 // Deleting a comment-only annotation removes the mark, unlike a comment on a highlight.
 await page.locator('.article-surface [data-comment-id="mark-fragments"]').getByRole('button', { name: 'Delete comment', exact: true }).click();
 expect(await keptBy()).toEqual([]);
 await page.getByRole('button', { name: 'Undo', exact: true }).click();
 expect(await keptBy()).toEqual(before);
 await expect(page.locator('mark[data-mark-id="mark-fragments"]')).toBeVisible();
 await page.getByRole('button', { name: 'Back to notebook', exact: true }).click();
 await expect(page.getByRole('list', { name: 'Pinned for this note' })).toContainText('Writing can begin with fragments.');
});

test('property conversion rejects representations that native controls would hide', async ({ page }) => {
 await create(page); await page.locator('details.note-properties > summary').click();
 await page.getByRole('button', { name: 'Add property' }).click();
 const row = page.locator('.custom-property').last();
 for (const [value, type] of [['0x10', 'number'], ['2026-99-99', 'date'], ['2026-02-30T12:30', 'datetime']]) {
  const input = row.getByLabel('Value for Property', { exact: true });
  await input.fill(value); await input.press('Tab');
  await row.getByLabel('Type for Property', { exact: true }).selectOption(type);
  await expect(row.getByLabel('Type for Property', { exact: true })).toHaveValue('text');
  await expect(input).toHaveValue(value);
 }
});

test('content export identifies targets of generated ID-based wiki links', async ({ page }) => {
 await create(page);
 const download = page.waitForEvent('download');
 await page.getByRole('button', { name: 'Download .md' }).click();
 const stream = await (await download).createReadStream(); let body = '';
 for await (const chunk of stream!) body += chunk.toString();
 expect(body).toContain('id: "source-attention"');
});
