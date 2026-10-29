import { expect, test, type Page } from '@playwright/test';

const ARTICLE = 'Attention needs an ending';
const WALK = 'The long way home';
const QUOTE = 'A stopping point is permission to do something with what you have read.';
const HIGHLIGHT = 'A useful margin gives half-formed responses somewhere to land without demanding that they become finished arguments.';
const margin = (page: Page) => page.getByRole('region', { name: 'Reference margin', exact: true });
const library = (page: Page) => page.getByRole('navigation', { name: 'Note library', exact: true });
const editor = (page: Page) => page.getByRole('textbox', { name: 'Markdown note', exact: true });
const marginTab = (page: Page, name: string) => margin(page).getByRole('tab', { name: new RegExp(`^${name}`) });

// Seed only browser-local data; no vault on the developer's filesystem participates.
test.beforeEach(async ({ page }) => {
  await page.route('**/api/vault', (route) => route.fulfill({ json: { changes: [], created: [], written: [], removed: [], skipped: [], conflicts: [] } }));
  await page.goto('/studies/notebook');
  await page.evaluate(({ article, quote, highlight }) => {
    localStorage.clear();
    localStorage.setItem('tdt-study-notebook-v1', JSON.stringify({
      version: 6,
      notes: [
        { id: 'source-attention', title: article, body: '', tags: [], sources: [article], saved: false, kept: [] },
        { id: 'working', title: 'Working note', body: 'Keep this caret here.', tags: [], sources: [article], saved: true, kept: [] },
        { id: 'map', title: 'Reading MOC', body: 'Follow [[Linked thought]].', tags: ['map'], sources: [], saved: true, kept: [] },
        { id: 'linked', title: 'Linked thought', body: 'A linked reference, not a replacement draft.', tags: [], sources: [], saved: true, kept: [] }
      ],
      openIds: ['source-attention'], activeId: 'source-attention', lastEdited: {},
      marks: [
        { sourceId: 'source-article', id: 'mark-stop', blockIndex: 1, startOffset: 0, endOffset: quote.length, quote, colour: 'amber', note: 'An ending invites thought.' },
        { sourceId: 'source-article', id: 'mark-margin', blockIndex: 2, startOffset: 0, endOffset: highlight.length, quote: highlight, colour: 'sage', note: null }
      ]
    }));
  }, { article: ARTICLE, quote: QUOTE, highlight: HIGHLIGHT });
  await page.reload();
  await page.getByRole('button', { name: /^(Notebook|Back to notebook)$/ }).click();
  await expect(page.locator('.notebook-workspace')).toBeVisible();
});

async function genericNote(page: Page) {
  await page.locator('.note-bar').getByRole('button', { name: 'New note', exact: true }).click();
  await expect(editor(page)).toBeVisible();
}
async function properties(page: Page) {
  const panel = page.locator('details.note-properties');
  if (!(await panel.evaluate((node: HTMLDetailsElement) => node.open))) await panel.locator('summary').click();
  return panel;
}
async function attachWalk(page: Page) {
  await properties(page);
  await page.getByRole('textbox', { name: 'Find a source', exact: true }).fill(WALK);
  await page.locator('.source-result').filter({ hasText: WALK }).click();
}
async function openWorking(page: Page) {
  await library(page).getByRole('button', { name: 'Open Working note', exact: true }).click();
  await expect(page.locator('#writing-title')).toHaveValue('Working note');
}

test('shortcut study routes focused editor keys without changing writing', async ({ page }) => {
  await openWorking(page);
  const writing = editor(page);
  await writing.click();
  await page.keyboard.press('ControlOrMeta+Home');
  const body = await writing.innerText();
  for (const modifier of ['Control', 'Meta']) {
    for (const [key, name] of [['o', 'Switch to a note'], ['k', 'Search all notes'], ['Shift+p', 'Search notes and commands']]) {
      await writing.focus();
      await page.keyboard.press('ControlOrMeta+Home');
      await expect(writing).toBeFocused();
      await page.keyboard.press(`${modifier}+${key}`);
      await expect(page.getByRole(key === 'k' ? 'searchbox' : 'combobox', { name })).toBeFocused();
      await expect(writing).toHaveText(body);
      if (key !== 'k') await page.keyboard.press('Escape');
    }
  }
});

test('shortcut study command, quick switch and creation use the selected action', async ({ page }) => {
  await openWorking(page);
  await page.keyboard.press('Control+o');
  const field = page.getByRole('combobox', { name: 'Switch to a note' });
  await field.fill('Reading MOC');
  await field.press('Enter');
  await expect(page.locator('#writing-title')).toHaveValue('Reading MOC');
  await page.keyboard.press('Control+o');
  await field.fill('Fresh study thought');
  await field.press('Enter');
  await expect(page.locator('#writing-title')).toHaveValue('Fresh study thought');
  await page.keyboard.press('Control+Shift+p');
  const command = page.getByRole('combobox', { name: 'Search notes and commands' });
  await command.fill('Working note');
  await command.press('Enter');
  await expect(page.locator('#writing-title')).toHaveValue('Working note');
  await page.keyboard.press('Control+k');
  await expect(library(page).getByRole('searchbox')).toBeFocused();
});

test('reader empty state offers plain New note and creates editable article writing', async ({ page }) => {
  const start = page.locator('.start-writing');
  await expect(start.locator('.eyebrow')).toHaveCount(0);
  await start.getByRole('button', { name: 'New note', exact: true }).click();
  await editor(page).fill('My response to the article.');
  await expect(editor(page)).toContainText('My response to the article.');
  await expect(await properties(page)).toContainText('Article');
  await expect(page.locator('.source-line')).toContainText(ARTICLE);
});

test('article note keeps its Article fact while allowing another source', async ({ page }) => {
  await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
  const panel = await properties(page);
  await expect(panel).toContainText('Article');
  await attachWalk(page);
  await expect(panel).toContainText(ARTICLE);
  await expect(page.locator('.source-line')).toContainText(WALK);
});

test('Sources opens the source attached to the active note, not the previous reading', async ({ page }) => {
  await genericNote(page);
  await attachWalk(page);
  await marginTab(page, 'Sources').click();
  const reader = margin(page).getByRole('region', { name: 'Article reader' });
  await expect(reader).toContainText(WALK);
  await expect(reader).not.toContainText(ARTICLE);
});

test('switching sources clears a pending comment before it can be saved against another article', async ({ page }) => {
  await openWorking(page);
  await attachWalk(page);
  await marginTab(page, 'Sources').click();
  const paragraph = margin(page).locator('.split-body [data-block-index="0"]');
  await paragraph.evaluate((element) => {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let text = walker.nextNode() as Text | null;
    while (text && text.length < 20) text = walker.nextNode() as Text | null;
    if (!text) throw new Error('Expected article text for a selection');
    const range = document.createRange();
    range.setStart(text, 0);
    range.setEnd(text, 20);
    const selection = window.getSelection()!;
    selection.removeAllRanges(); selection.addRange(range);
  });
  await paragraph.dispatchEvent('pointerup', { button: 0 });
  await margin(page).getByRole('group', { name: 'Mark the selection', exact: true }).getByRole('button', { name: 'Comment', exact: true }).click();
  await margin(page).getByRole('textbox', { name: 'Comment', exact: true }).fill('This belongs to the first article.');
  const walking = margin(page).getByRole('group', { name: 'Sources beside your writing', exact: true }).getByRole('button', { name: WALK, exact: true });
  await walking.focus(); await walking.press('Enter');
  await expect(margin(page).getByRole('region', { name: 'Article reader', exact: true })).toContainText(WALK);
  await expect(margin(page).getByRole('textbox', { name: 'Comment', exact: true })).toHaveCount(0);
});

test('direct source attachment updates modification time and the article return mapping', async ({ page }) => {
  await openWorking(page);
  await page.getByRole('button', { name: 'Add source', exact: true }).click();
  const picker = page.getByRole('group', { name: 'Note sources', exact: true });
  await picker.getByRole('textbox', { name: 'Find a source', exact: true }).fill(WALK);
  await picker.getByRole('button', { name: /The long way home/ }).click();
  const data = await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!));
  expect(data.notes.find((note: { id: string }) => note.id === 'working').updatedAt).toEqual(expect.any(String));
  expect(data.lastEdited['source-walk']).toBe('working');
});

test('removing the displayed source switches the Sources panel to a remaining attachment', async ({ page }) => {
  await openWorking(page);
  await attachWalk(page);
  await marginTab(page, 'Sources').click();
  await expect(margin(page).getByRole('region', { name: 'Article reader' })).toContainText(ARTICLE);
  await page.getByRole('button', { name: `Remove source ${ARTICLE}`, exact: true }).click();
  await expect(margin(page).getByRole('region', { name: 'Article reader' })).toContainText(WALK);
});

test('margin tabs expose Comments and keyboard roving selection', async ({ page }) => {
  await genericNote(page);
  const highlights = marginTab(page, 'Comments');
  const sources = marginTab(page, 'Sources');
  const links = marginTab(page, 'Links');
  await highlights.focus();
  for (const [key, target] of [['ArrowRight', sources], ['ArrowRight', links], ['ArrowRight', highlights], ['ArrowLeft', links], ['Home', highlights], ['End', links]] as const) {
    await page.keyboard.press(key);
    await expect(target).toBeFocused();
    await expect(target).toHaveAttribute('aria-selected', 'true');
    await expect(target).toHaveAttribute('tabindex', '0');
    await expect(margin(page).getByRole('tab', { selected: true })).toHaveCount(1);
    await expect(margin(page).locator('[role="tab"][tabindex="0"]')).toHaveCount(1);
  }
});

test('reference MOC navigation stays in the margin and Back restores the previous panel', async ({ page }) => {
  await openWorking(page);
  await editor(page).focus();
  await editor(page).press('ControlOrMeta+Home');
  await editor(page).press('ArrowRight');
  const selection = () => editor(page).evaluate((node) => {
    const selected = window.getSelection();
    if (!selected?.anchorNode || !node.contains(selected.anchorNode)) return null;
    const range = document.createRange(); range.selectNodeContents(node); range.setEnd(selected.anchorNode, selected.anchorOffset);
    return range.toString().length;
  });
  const before = await selection();
  await library(page).getByRole('button', { name: 'Read Reading MOC in the margin', exact: true }).click();
  await expect(margin(page).getByRole('heading', { name: 'Note reference', exact: true })).toBeVisible();
  await expect(margin(page).getByRole('tab', { selected: true })).toHaveCount(0);
  await expect(margin(page).getByRole('heading', { name: 'Reading MOC', exact: true })).toBeVisible();
  await margin(page).getByRole('link', { name: 'Linked thought', exact: true }).click();
  await expect(margin(page).getByRole('heading', { name: 'Linked thought', exact: true })).toBeVisible();
  await expect(page.locator('#writing-title')).toHaveValue('Working note');
  await expect(editor(page)).toContainText('Keep this caret here.');
  await editor(page).focus();
  expect(await selection()).toBe(before);
  await margin(page).getByRole('button', { name: 'Back', exact: true }).click();
  await expect(margin(page).getByRole('heading', { name: 'Reading MOC', exact: true })).toBeVisible();
  await margin(page).getByRole('button', { name: 'Back', exact: true }).click();
  await expect(marginTab(page, 'Comments')).toHaveAttribute('aria-selected', 'true');
  await expect(margin(page).getByRole('heading', { name: 'Note reference', exact: true })).toHaveCount(0);
});

test('pinning a comment displays it once and retains the comment total', async ({ page }) => {
  await openWorking(page);
  const counts = page.locator('.writing-footer [role="status"]');
  const totalBefore = await counts.textContent();
  await expect(counts).toContainText('1');
  await margin(page).getByRole('button', { name: 'Pin for this note', exact: true }).first().click();
  await expect(margin(page).getByRole('list', { name: 'Pinned for this note', exact: true })).toContainText(QUOTE);
  await expect(margin(page).getByRole('button', { name: `“${QUOTE}”`, exact: true })).toHaveCount(1);
  await expect(margin(page).getByRole('button', { name: 'Unpin', exact: true })).toHaveCount(1);
  await expect(counts).toHaveText(totalBefore!);
  await margin(page).getByRole('button', { name: 'Unpin', exact: true }).click();
  await expect(margin(page).getByRole('button', { name: `“${QUOTE}”`, exact: true })).toHaveCount(1);
  await expect(counts).toHaveText(totalBefore!);
});

test('the Comments tab excludes bare highlights and type filters, while Sources keeps highlights', async ({ page }) => {
  await openWorking(page);
  await expect(margin(page).getByRole('button', { name: `“${HIGHLIGHT}”`, exact: true })).toHaveCount(0);
  await expect(margin(page).getByRole('combobox', { name: 'Show', exact: true })).toHaveCount(0);
  await expect(marginTab(page, 'Comments')).toBeVisible();
  await expect(margin(page).getByRole('button', { name: `“${QUOTE}”`, exact: true })).toHaveCount(1);
  await expect(page.locator('.writing-footer [role="status"]')).toHaveText('1 comment');
  await marginTab(page, 'Sources').click();
  await expect(margin(page).locator('[data-mark-id="mark-margin"]')).toContainText(HIGHLIGHT);
});

test('a previously pinned bare highlight stays stored without appearing as a notebook comment', async ({ page }) => {
  await page.evaluate(() => {
    const data = JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!);
    data.notes.find((note: { id: string }) => note.id === 'working').kept = ['mark-margin'];
    localStorage.setItem('tdt-study-notebook-v1', JSON.stringify(data));
  });
  await page.reload();
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
  await openWorking(page);
  await expect(margin(page).getByRole('list', { name: 'Pinned for this note', exact: true })).toHaveCount(0);
  await expect(margin(page).getByRole('button', { name: `“${HIGHLIGHT}”`, exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!).notes.find((note: { id: string }) => note.id === 'working').kept)).toEqual(['mark-margin']);
});

test('ordinary library click still opens the selected note in the centre', async ({ page }) => {
  await library(page).getByRole('button', { name: 'Open Reading MOC', exact: true }).click();
  await expect(page.locator('#writing-title')).toHaveValue('Reading MOC');
  await expect(editor(page)).toContainText('Follow');
});

test('Add source is available directly beside writing without opening Properties', async ({ page }) => {
  await genericNote(page);
  await page.getByRole('button', { name: 'Add source', exact: true }).click();
  await expect(page.locator('details.note-properties')).not.toHaveAttribute('open', '');
  const picker = page.getByRole('group', { name: 'Note sources', exact: true });
  await expect(picker.getByRole('textbox', { name: 'Find a source', exact: true })).toBeFocused();
  await picker.getByRole('textbox', { name: 'Find a source', exact: true }).fill(WALK);
  await picker.getByRole('button', { name: /The long way home/ }).click();
  await expect(page.locator('.source-line')).toContainText(WALK);
});

test('related notes open as references and Back restores the Sources tab and focus', async ({ page }) => {
  await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
  await marginTab(page, 'Links').click();
  await margin(page).getByRole('button', { name: 'Working note', exact: false }).click();
  await expect(page.locator('#writing-title')).toHaveValue('Untitled');
  await expect(margin(page).getByRole('heading', { name: 'Working note', exact: true })).toBeVisible();
  await margin(page).getByRole('button', { name: 'Back', exact: true }).click();
  await expect(marginTab(page, 'Links')).toBeFocused();
  await marginTab(page, 'Sources').click();
  await library(page).getByRole('button', { name: 'Read Reading MOC in the margin', exact: true }).click();
  await margin(page).getByRole('button', { name: 'Back', exact: true }).click();
  await expect(marginTab(page, 'Sources')).toHaveAttribute('aria-selected', 'true');
  await expect(marginTab(page, 'Sources')).toBeFocused();
});

test('the narrow margin overlays full-width writing and removes covered controls from keyboard access', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Close margin', exact: true }).click();
  await page.getByRole('button', { name: 'Close library', exact: true }).click();
  await genericNote(page);
  await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
  expect(await page.locator('.writing-panel').evaluate((element) => element.clientWidth)).toBeGreaterThanOrEqual(389);
  await expect(page.locator('.writing-panel')).toHaveAttribute('inert', '');
  await page.getByRole('button', { name: 'Close margin', exact: true }).click();
  await expect(page.locator('.writing-panel')).not.toHaveAttribute('inert', '');
  await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toBeFocused();
  await expect(editor(page)).toBeVisible();
});

test('the search shortcut replaces the narrow margin with the accessible library', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Close margin', exact: true }).click();
  await page.getByRole('button', { name: 'Close library', exact: true }).click();
  await genericNote(page);
  await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
  await page.keyboard.press('ControlOrMeta+k');
  await expect(library(page).getByRole('searchbox')).toBeFocused();
  await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
});

test('a narrow source-free note can add a source from the Sources overlay', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  // A resize retains panel preferences; close them before starting this journey.
  await page.getByRole('button', { name: 'Close margin', exact: true }).click();
  await page.getByRole('button', { name: 'Close library', exact: true }).click();
  await genericNote(page);
  await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
  await marginTab(page, 'Sources').click();
  await margin(page).getByRole('button', { name: 'Add source', exact: true }).click();
  await expect(page.getByRole('group', { name: 'Note sources', exact: true })).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Find a source', exact: true })).toBeFocused();
});

test('a source-free note does not inherit marks or totals from previous reading', async ({ page }) => {
  await genericNote(page);
  await expect(page.locator('.source-line')).toBeEmpty();
  await expect(margin(page).getByRole('region', { name: `Comments from ${ARTICLE}`, exact: true })).toHaveCount(0);
  await expect(margin(page).getByRole('button', { name: `“${QUOTE}”`, exact: true })).toHaveCount(0);
  await expect(page.locator('.writing-footer [role="status"]')).toHaveText('0 comments');
  await marginTab(page, 'Sources').click();
  await expect(margin(page).getByRole('region', { name: 'Article reader' })).toHaveCount(0);
});
