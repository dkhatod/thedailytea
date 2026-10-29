import { expect, test, type Locator, type Page } from '@playwright/test';

const commented = 'A stopping point is permission to do something with what you have read.';
const bare = 'A useful margin gives half-formed responses somewhere to land without demanding that they become finished arguments.';

async function openReader(page: Page) {
  await page.route('**/api/vault', route => route.fulfill({ json: { changes: [], created: [], written: [], removed: [], skipped: [], conflicts: [] } }));
  await page.goto('/studies/notebook');
  await page.evaluate(({ commented, bare }) => {
    localStorage.clear();
    localStorage.setItem('tdt-study-notebook-v1', JSON.stringify({
      version: 6,
      notes: [
        { id: 'source-attention', title: 'Attention needs an ending', body: '', tags: [], sources: ['Attention needs an ending'], saved: false, kept: [] },
        { id: 'working', title: 'Geometry', body: 'A working note.', tags: [], sources: ['Attention needs an ending'], saved: true, kept: [] }
      ],
      openIds: ['working'], activeId: 'working', lastEdited: {},
      marks: [
        { sourceId: 'source-article', id: 'commented', blockIndex: 1, startOffset: 0, endOffset: commented.length, quote: commented, colour: 'amber', note: 'An ending invites thought.' },
        { sourceId: 'source-article', id: 'bare', blockIndex: 2, startOffset: 0, endOffset: bare.length, quote: bare, colour: 'sage', note: null }
      ]
    }));
  }, { commented, bare });
  await page.reload();
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
  if (!(await page.getByRole('region', { name: 'Reference margin', exact: true }).isVisible())) {
    await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
  }
  await page.getByRole('region', { name: 'Reference margin', exact: true }).getByRole('tab', { name: /^Sources/ }).click();
  await expect(page.locator('.split-reader')).toBeVisible();
  await page.evaluate(async () => { await document.fonts.load('17px "Source Serif 4"'); await document.fonts.ready; });
}

async function geometry(mark: Locator) {
  return mark.evaluate(node => {
    const button = node.closest('button')!;
    const range = document.createRange(); range.selectNodeContents(node);
    const rects = (list: DOMRectList) => Array.from(list, r => ({ left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width }));
    return { mark: rects(node.getClientRects()), text: rects(range.getClientRects()), buttonDisplay: getComputedStyle(button).display, markDisplay: getComputedStyle(node).display };
  });
}

test('wrapped highlights paint only their text fragments', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openReader(page);
  const data = [];
  for (const id of ['commented', 'bare']) {
    const mark = page.locator(`[data-mark-id="${id}"]`);
    await mark.scrollIntoViewIfNeeded();
    const measured = await geometry(mark);
    data.push({ id, ...measured });
    await page.screenshot({ path: testInfo.outputPath(`${id}.png`) });
  }
  console.log('fragment geometry:', JSON.stringify(data));
  const excesses = data.map(({ id, mark, text }) => {
    expect(text.length, `${id} must wrap`).toBeGreaterThan(1);
    const lastText = text.at(-1)!;
    const lastMark = mark.filter(rect => Math.abs(rect.top - lastText.top) < 12).at(-1)!;
    expect(lastMark, `${id} has a painted fragment on its final line`).toBeTruthy();
    return { id, excess: lastMark.right - lastText.right };
  });
  expect(excesses, 'neither bare nor commented paint extends beyond final text').toEqual([
    { id: 'commented', excess: expect.any(Number) }, { id: 'bare', excess: expect.any(Number) }
  ]);
  for (const { id, excess } of excesses) expect(excess, `${id} paint extends beyond final text`).toBeLessThanOrEqual(3);
});

for (const width of [390, 1440]) {
  for (const palette of ['Paper', 'Sepia', 'Slate']) {
    test(`${width}px ${palette}: fragments, native actions and selection`, async ({ page }, testInfo) => {
      await page.setViewportSize({ width, height: 960 });
      await openReader(page);
      await page.getByLabel('Settings', { exact: true }).click();
      await page.getByRole('button', { name: palette, exact: true }).click();
      for (const intensity of ['Quiet', 'Balanced', 'Visible']) {
        await page.getByRole('button', { name: intensity, exact: true }).click();
        await expect(page.locator('.split-reader')).toHaveAttribute('data-intensity', intensity.toLowerCase());
        for (const id of ['bare', 'commented']) {
          const measured = await geometry(page.locator(`[data-mark-id="${id}"]`));
          expect(measured.text.length, `${id} must wrap at ${width}px`).toBeGreaterThan(1);
          expect(measured.mark.length, `${id} paints each text fragment`).toBe(measured.text.length);
          for (let i = 0; i < measured.text.length; i++) {
            expect(Math.abs(measured.mark[i].right - measured.text[i].right)).toBeLessThanOrEqual(3);
          }
        }
      }
      await page.getByLabel('Settings', { exact: true }).click();
      const commentedButton = page.getByRole('button', { name: 'Open comment', exact: true });
      const bareButton = page.getByRole('button', { name: 'Open highlight', exact: true });
      const card = page.locator('[data-comment-id="commented"]');
      await commentedButton.click();
      await expect(card).toHaveClass(/revealed/);
      await expect(card).not.toHaveClass(/revealed/, { timeout: 5000 });
      if (testInfo.project.name === 'webkit') {
        await page.keyboard.press('Tab');
        await commentedButton.focus();
      } else {
        await page.locator('.split-body [data-block-index="1"]').focus();
        await page.keyboard.press('Tab');
      }
      await expect(commentedButton).toBeFocused();
      await expect.poll(() => commentedButton.evaluate(node => getComputedStyle(node).outlineStyle)).not.toBe('none');
      await commentedButton.scrollIntoViewIfNeeded();
      await page.screenshot({ path: testInfo.outputPath('focus.png') });
      await commentedButton.press('Enter');
      await expect(card).toHaveClass(/revealed/);
      await bareButton.focus();
      await expect(bareButton).toBeFocused();
      const bareClicks = await bareButton.evaluate(node => {
        const count = { value: 0 };
        node.addEventListener('click', () => count.value++);
        (node as HTMLElement & { __clickCount?: { value: number } }).__clickCount = count;
        return count.value;
      });
      await bareButton.press('Space');
      await bareButton.click();
      expect(await bareButton.evaluate(node => (node as HTMLElement & { __clickCount: { value: number } }).__clickCount.value)).toBe(bareClicks + 2);
      await bareButton.scrollIntoViewIfNeeded();
      await page.screenshot({ path: testInfo.outputPath('appearance.png') });
      const selected = await page.locator('.split-body [data-block-index="2"]').evaluate(node => {
        const marked = node.querySelector('mark')!.firstChild!;
        const after = node.lastChild!;
        const range = document.createRange();
        range.setStart(marked, 2);
        range.setEnd(after, Math.min(12, after.textContent!.length));
        const selection = window.getSelection()!;
        selection.removeAllRanges(); selection.addRange(range);
        return selection.toString();
      });
      expect(selected).toContain('arguments.');
      expect(selected).toContain('A question');
      await page.locator('.split-body [data-block-index="2"]').dispatchEvent('pointerup');
      await expect(page.getByRole('group', { name: 'Mark the selection' })).toBeVisible();
    });
  }
}
