import { expect, test, type Page } from '@playwright/test';

// The shell owns three panels: a rail of toggles, a library on the left and a
// reference margin on the right. No panel is a route, so none of this may
// change the writing, the caret or the saved draft.

const library = (page: Page) => page.getByRole('navigation', { name: 'Note library' });
const margin = (page: Page) => page.getByRole('region', { name: 'Reference margin' });

async function notebook(page: Page) {
  await page.getByRole('button', { name: /^(Notebook|Back to notebook)$/ }).click();
  const create = page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true });
  if (await create.isVisible()) await create.click();
}

test('one notebook entry, explicit source-note creation and an unambiguous reader return', async ({ page }) => {
  await page.goto('/studies/notebook');
  const reader = page.getByRole('dialog', { name: 'Attention needs an ending', exact: true });
  await expect(reader.getByRole('button', { name: 'Write', exact: true })).toHaveCount(0);
  // The panel toggles are rail buttons; the rail itself is not a way into the notebook.
  await expect(reader.getByRole('button', { name: 'Notes library', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
  await expect(page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true })).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Markdown note', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Note title', exact: true })).toHaveValue('Untitled');
  await expect(page.getByRole('button', { name: 'Save note', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: '← Read article', exact: true }).click();
  await expect(reader.getByRole('button', { name: 'Back to notebook', exact: true })).toHaveCount(1);
  await expect(reader.getByRole('button', { name: 'Notebook', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Back to notebook', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Note title', exact: true })).toHaveValue('Untitled');
});

test('the top bar toggles each panel independently and reports its state', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/studies/notebook');
  await notebook(page);
  const libraryToggle = page.getByRole('button', { name: 'Notes library', exact: true });
  const marginToggle = page.getByRole('button', { name: 'Reference margin', exact: true });
  await expect(libraryToggle).toHaveAttribute('aria-pressed', 'true');
  await libraryToggle.click();
  await expect(libraryToggle).toHaveAttribute('aria-pressed', 'false');
  await expect(library(page)).toHaveCount(0);
  await expect(marginToggle).toHaveAttribute('aria-pressed', 'true');
  await expect(margin(page)).toBeVisible();
  await marginToggle.click();
  await expect(marginToggle).toHaveAttribute('aria-pressed', 'false');
  await expect(margin(page)).toHaveCount(0);
  await expect(page.locator('.note-bar')).toBeVisible();
});

test('New note immediately creates a recoverable Untitled library entry without a naming dialog', async ({ page }) => {
  await page.goto('/studies/notebook');
  await notebook(page);
  await page.locator('.note-bar').getByRole('button', { name: 'New note', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Note title', exact: true })).toHaveValue('Untitled');
  await expect(page.getByRole('button', { name: 'Create note', exact: true })).toHaveCount(0);
  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!).notes.filter((n: { title: string; saved: boolean }) => n.title === 'Untitled' && n.saved));
  // One for this session's source note, one for this New note. Nothing else.
  expect(saved).toHaveLength(2);
  await page.reload();
  await notebook(page);
  await expect(page.getByRole('button', { name: 'Open Untitled', exact: true })).toHaveCount(2);
});

test('renaming a linked note preserves its incoming connection and source identity', async ({ page }) => {
  await page.goto('/studies/notebook');
  await notebook(page);
  await library(page).getByRole('button', { name: 'Open A stopping point', exact: true }).click();
  const title = page.getByRole('textbox', { name: 'Note title', exact: true });
  await expect(title).toHaveValue('A stopping point');
  await title.fill('A place to respond');
  await title.press('Enter');
  await library(page).getByRole('button', { name: 'Open Walking makes room for thought', exact: true }).click();
  await page.getByRole('button', { name: 'Read note', exact: true }).click();
  const references = page.locator('#writing-panel');
  await expect(references.getByRole('link', { name: 'A place to respond', exact: true })).toBeVisible();
  await references.getByRole('link', { name: 'A place to respond', exact: true }).click();
  await expect(title).toHaveValue('A place to respond');
  await expect(page.getByRole('textbox', { name: 'Markdown note', exact: true })).toContainText('An ending gives an experience a shape');
  await expect(title).toHaveValue('A place to respond');
});

test('a library click opens the note; the modifier peeks in the margin instead', async ({ page }) => {
  await page.goto('/studies/notebook');
  await notebook(page);
  const editor = page.getByRole('textbox', { name: 'Markdown note', exact: true });
  await editor.fill('My own words must survive inspection.');
  const title = page.getByRole('textbox', { name: 'Note title', exact: true });
  await title.fill('Attention needs an ending');
  await title.press('Enter');
  await library(page).getByRole('button', { name: 'Open A stopping point', exact: true }).click();
  await expect(title).toHaveValue('A stopping point');
  await expect(editor).toContainText('An ending gives an experience a shape');
  // ⌘-click peeks instead of replacing the writing target.
  await library(page).getByRole('button', { name: 'Open Walking makes room for thought', exact: true }).click({ modifiers: ['Meta'] });
  await expect(title).toHaveValue('A stopping point');
  await expect(margin(page).getByRole('heading', { name: 'Walking makes room for thought', exact: true })).toBeVisible();
});
