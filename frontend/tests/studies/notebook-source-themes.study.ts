import { expect, test, type Locator, type Page } from '@playwright/test';

const colours = ['amber', 'sage', 'sky', 'rose'];

// Resolve CSS Color 4 through canvas, then composite each ancestor background.
async function contrast(target: Locator, property = 'color') {
  return target.evaluate((node, property) => {
    const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
    const rgba = (css: string) => {
      ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = css; ctx.fillRect(0, 0, 1, 1);
      const data = ctx.getImageData(0, 0, 1, 1).data;
      return [data[0], data[1], data[2], data[3] / 255];
    };
    const over = (fg: number[], bg: number[]) => fg.slice(0, 3).map((v, i) => v * fg[3] + bg[i] * (1 - fg[3]));
    const ancestors: Element[] = [];
    for (let el: Element | null = node; el; el = el.parentElement) ancestors.unshift(el);
    let bg = [255, 255, 255];
    for (const el of ancestors) bg = over(rgba(getComputedStyle(el).backgroundColor), bg);
    const fg = over(rgba(getComputedStyle(node).getPropertyValue(property)), bg);
    const luminance = (rgb: number[]) => rgb.map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
    const a = luminance(fg), b = luminance(bg);
    return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
  }, property);
}

async function selectPassage(page: Page) {
  const paragraph = page.locator('.split-body [data-block-index="0"]');
  await paragraph.evaluate(node => {
    const text = document.createTreeWalker(node, NodeFilter.SHOW_TEXT).nextNode()!;
    const range = document.createRange(); range.setStart(text, 0); range.setEnd(text, 12);
    window.getSelection()!.removeAllRanges(); window.getSelection()!.addRange(range);
  });
  await paragraph.dispatchEvent('pointerup');
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/vault', route => route.fulfill({ json: { changes: [], created: [], written: [], removed: [], skipped: [], conflicts: [] } }));
  await page.goto('/studies/notebook');
  await expect(page.getByRole('button', { name: 'Notebook', exact: true })).toBeEnabled();
  await page.evaluate(colours => {
    localStorage.clear();
    localStorage.setItem('tdt-study-notebook-v1', JSON.stringify({
      version: 6,
      notes: [
        { id: 'source-attention', title: 'Attention needs an ending', body: '', tags: [], sources: ['Attention needs an ending'], saved: false, kept: [] },
        { id: 'working', title: 'Theme check', body: 'A working note.', tags: [], sources: ['Attention needs an ending'], saved: true, kept: [] }
      ],
      openIds: ['working'], activeId: 'working', lastEdited: {},
      marks: colours.map((colour, i) => ({ sourceId: 'source-article', id: `theme-${colour}`, blockIndex: 1, startOffset: i * 14, endOffset: i * 14 + 12, quote: 'Stored quote', colour, note: null }))
    }));
  }, colours);
  await page.reload();
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
  await page.getByRole('region', { name: 'Reference margin', exact: true }).getByRole('tab', { name: /^Sources/ }).click();
  await expect(page.locator('.split-reader')).toBeVisible();
});

for (const palette of ['Paper', 'Sepia', 'Slate']) {
  test(`${palette}: all source colours retain readable text at each intensity`, async ({ page }) => {
    await page.getByLabel('Settings', { exact: true }).click();
    await page.getByRole('button', { name: palette, exact: true }).click();
    for (const intensity of ['Quiet', 'Balanced', 'Visible']) {
      await page.getByRole('button', { name: intensity, exact: true }).click();
      await expect(page.locator('.split-reader')).toHaveAttribute('data-intensity', intensity.toLowerCase());
      for (const colour of colours) {
        const mark = page.locator(`.split-body mark[data-colour="${colour}"]`);
        const text = mark.locator('button');
        expect(await contrast(text), `${palette}/${intensity}/${colour}`).toBeGreaterThanOrEqual(4.5);
        if (intensity === 'Quiet') {
          await expect(mark).toHaveCSS('border-bottom-width', '2px');
          expect(await contrast(mark, 'border-bottom-color'), `${palette}/${colour}/quiet indicator`).toBeGreaterThanOrEqual(3);
        }
        await text.hover({ force: true });
        expect(await contrast(text), `${palette}/${intensity}/${colour}/hover`).toBeGreaterThanOrEqual(4.5);
        await mark.evaluate(node => node.classList.add('flash'));
        expect(await contrast(text), `${palette}/${intensity}/${colour}/flash`).toBeGreaterThanOrEqual(4.5);
        await mark.evaluate(node => node.classList.remove('flash'));
      }
    }
    await page.locator('.note-bar').click();
    await selectPassage(page);
    const toolbar = page.getByRole('group', { name: 'Mark the selection', exact: true });
    for (const label of ['Highlight', 'Comment']) {
      const button = toolbar.getByRole('button', { name: label, exact: true });
      expect(await contrast(button), `${palette}/toolbar/${label}`).toBeGreaterThanOrEqual(4.5);
      await button.hover();
      expect(await contrast(button), `${palette}/toolbar/${label}/hover`).toBeGreaterThanOrEqual(4.5);
    }
    const comment = toolbar.getByRole('button', { name: 'Comment', exact: true });
    await comment.focus(); await comment.press('Enter');
    await expect(page.getByRole('textbox', { name: 'Comment', exact: true })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(page.locator('#split-comment')).toHaveCount(0);
    await selectPassage(page);
    await toolbar.getByRole('button', { name: 'Comment', exact: true }).press('Enter');
    await page.getByRole('textbox', { name: 'Comment', exact: true }).fill('Keyboard saved comment');
    await page.locator('.split-composer').getByRole('button', { name: 'Save comment', exact: true }).press('Enter');
    await expect(page.locator('.split-comments .comment-card').getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveValue('Keyboard saved comment');
    await page.keyboard.press('Escape');
    await expect(page.locator('.split-comments .comment-card')).toContainText('Keyboard saved comment');
  });
}
