import { expect, test, type Page } from '@playwright/test';

const NOTE = 'A stopping point';
async function open(page: Page, width = 1440) {
  await page.setViewportSize({ width, height: 960 });
  await page.route('**/api/vault', route => route.fulfill({ json: { changes: [], created: [], written: [], removed: [], skipped: [], conflicts: [] } }));
  await page.goto('/studies/notebook');
  await expect(page.getByRole('button', { name: 'Notebook', exact: true })).toBeEnabled();
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
}
async function create(page: Page) {
  await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
}
async function theme(page: Page, name: string) {
  const menu = page.locator('.view-menu');
  await menu.locator('summary').click();
  await menu.getByRole('button', { name, exact: true }).click();
  await menu.locator('summary').click();
}

for (const width of [1440, 390]) {
  test(`reader notebook control is icon-only beside comments at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 960 });
    await page.route('**/api/vault', route => route.fulfill({ json: { changes: [], created: [], written: [], removed: [], skipped: [], conflicts: [] } }));
    await page.goto('/studies/notebook');
    const checkIcon = async (label: string) => {
      const control = page.getByRole('button', { name: label, exact: true });
      await expect(control).toBeEnabled();
      expect(await control.getAttribute('title')).toBe(label);
      await expect(control).toHaveText('');
      await expect(control.locator('svg')).toHaveCount(1);
      const box = (await control.boundingBox())!;
      const appearance = (await page.getByRole('button', { name: 'Reading appearance', exact: true }).boundingBox())!;
      expect(box.x + box.width).toBeLessThanOrEqual(appearance.x);
      if (width === 1440) {
        const comments = page.getByRole('button', { name: /^(Hide|Show) comments$/ });
        expect(await comments.evaluate(node => node.previousElementSibling?.getAttribute('aria-label'))).toBe(label);
      }
      return control;
    };
    await (await checkIcon('Notebook')).press('Enter');
    await expect(page.locator('.notebook-workspace')).toBeVisible();
    await create(page);
    await page.getByRole('textbox', { name: 'Markdown note', exact: true }).fill('A thought to keep while reading.');
    await page.getByRole('button', { name: '← Read article', exact: true }).click();
    await (await checkIcon('Back to notebook')).press('Enter');
    await expect(page.getByRole('textbox', { name: 'Markdown note', exact: true })).toContainText('A thought to keep while reading.');
  });
}

for (const name of ['Paper', 'Sepia', 'Slate']) {
  test(`${name} headings, wiki links and margin labels have readable theme colors`, async ({ page }) => {
    await open(page); await create(page); await theme(page, name);
    await page.getByRole('textbox', { name: 'Markdown note', exact: true }).fill(`## A section to read\n\nCompare [[${NOTE}]].`);
    await page.locator('#writing-title').focus();
    const contrasts = await page.locator('.cm-content').evaluate(element => {
      const rgb = (value: string) => value.match(/[\d.]+/g)!.slice(0, 3).map(Number);
      const luminance = (value: string) => rgb(value).map(n => n / 255).map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4).reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0);
      const background = luminance(getComputedStyle(element.closest('.notebook-study')!).backgroundColor);
      const samples = ['.cm-header-2', '.cm-wikilink'].map(selector => ({ node: element.querySelector(selector)!, background }));
      samples.push({ node: document.querySelector('.comments-count')!, background: luminance(getComputedStyle(document.querySelector('.margin-pane')!).backgroundColor) });
      return samples.map(sample => {
        const foreground = luminance(getComputedStyle(sample.node).color);
        return (Math.max(sample.background, foreground) + .05) / (Math.min(sample.background, foreground) + .05);
      });
    });
    expect(contrasts[0]).toBeGreaterThanOrEqual(4.5);
    expect(contrasts[1]).toBeGreaterThanOrEqual(4.5);
    expect(contrasts[2]).toBeGreaterThanOrEqual(4.5);
    await page.getByRole('button', { name: 'Read note', exact: true }).click();
    await expect(page.locator('.writing-scroll').getByRole('heading', { name: 'A section to read', exact: true })).toBeVisible();
  });
}

for (const palette of ['Paper', 'Sepia']) {
  test(`${palette} separates writing, reference context and comment cards`, async ({ page }) => {
    await open(page); await create(page); await theme(page, palette);
    await page.getByRole('button', { name: 'Pin for this note', exact: true }).first().click();
    const colors = await page.evaluate(() => {
      const style = (selector: string) => getComputedStyle(document.querySelector(selector)!);
      return {
        writing: style('.notebook-study').backgroundColor, library: style('.library-panel').backgroundColor,
        ribbon: style('.study-ribbon').backgroundColor, margin: style('.margin-pane').backgroundColor,
        normal: style('.capture:not(.pinned-capture)').backgroundColor, pinned: style('.pinned-capture').backgroundColor,
        divider: style('.margin-pane').borderLeftColor, pinBorder: style('.pinned-capture').borderTopColor,
        writingBorder: style('.writing-footer').borderTopColor
      };
    });
    expect(colors.margin).not.toBe(colors.library);
    expect(colors.ribbon).toBe(colors.library);
    expect(colors.pinned).toBe(colors.normal);
    expect(colors.pinBorder).toBe(colors.divider);
    expect(colors.divider).toBe(colors.writingBorder);
    const channels = (value: string) => value.match(/\d+/g)!.map(Number);
    // Design tolerances, not accessibility or sustained-comfort standards.
    for (const surface of [colors.writing, colors.margin, colors.library, colors.normal]) {
      const [r, g, b] = channels(surface);
      if (palette === 'Sepia') {
        expect(r).toBeGreaterThan(g);
        expect(g).toBeGreaterThan(b);
        expect(r - b).toBeGreaterThanOrEqual(26);
        expect(r - b).toBeLessThanOrEqual(40);
      } else {
        expect(Math.max(r, g, b) - Math.min(r, g, b)).toBeLessThanOrEqual(6);
      }
    }
    channels(colors.margin).forEach((channel, i) => {
      const writing = channels(colors.writing)[i];
      const library = channels(colors.library)[i];
      const card = channels(colors.normal)[i];
      expect(writing - channel).toBeGreaterThanOrEqual(8);
      expect(writing - channel).toBeLessThanOrEqual(14);
      expect(writing - library).toBeGreaterThan(0);
      expect(writing - library).toBeLessThan(writing - channel);
      expect(card - channel).toBeGreaterThanOrEqual(12);
      expect(card - channel).toBeLessThanOrEqual(18);
    });
  });
}

test('theme switching keeps Paper, Sepia and Slate colors and pinned states isolated', async ({ page }) => {
  await open(page); await create(page); await theme(page, 'Sepia');
  await page.getByRole('button', { name: 'Pin for this note', exact: true }).first().click();
  for (const [name, writing, ink, panel, note, line, library, pinBorder] of [
    ['Paper', 'rgb(248, 248, 246)', 'rgb(40, 43, 46)', 'rgb(236, 236, 234)', 'rgb(253, 253, 251)', 'rgb(212, 214, 213)', 'rgb(244, 244, 241)', 'rgb(212, 214, 213)'],
    ['Slate', 'rgb(28, 26, 23)', 'rgb(233, 224, 206)', 'rgb(35, 32, 28)', 'rgb(40, 37, 33)', 'rgb(58, 53, 44)', 'rgb(40, 37, 33)', 'rgb(203, 176, 114)'],
    ['Sepia', 'rgb(248, 239, 219)', 'rgb(53, 39, 31)', 'rgb(238, 228, 209)', 'rgb(252, 243, 223)', 'rgb(216, 198, 165)', 'rgb(243, 233, 212)', 'rgb(216, 198, 165)']
  ]) {
    await theme(page, name);
    await expect(page.locator('.notebook-study')).toHaveCSS('background-color', writing);
    await expect(page.locator('.notebook-study')).toHaveCSS('color', ink);
    await expect(page.locator('.margin-pane')).toHaveCSS('background-color', panel);
    await expect(page.locator('.margin-pane')).toHaveCSS('border-left-color', line);
    await expect(page.locator('.capture').first()).toHaveCSS('background-color', note);
    await expect(page.locator('.pinned-capture')).toHaveCSS('border-top-color', pinBorder);
    await expect(page.locator('.library-panel')).toHaveCSS('background-color', library);
  }
});

for (const width of [760, 820, 900]) {
  test(`entering Notebook at ${width}px starts with accessible writing, not a covering margin`, async ({ page }) => {
    await open(page, width);
    await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
    await create(page);
    await expect(page.getByRole('textbox', { name: 'Markdown note', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
    await expect(page.locator('.writing-panel')).toHaveAttribute('inert', '');
    await page.getByRole('button', { name: 'Close margin', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toBeFocused();
  });
}

test('the library yields space to writing at intermediate desktop widths', async ({ page }) => {
  await open(page, 1200);
  const toggle = page.getByRole('button', { name: 'Notes library', exact: true });
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await create(page);
  await toggle.click();
  await expect(page.locator('.writing-panel')).toHaveAttribute('inert', '');
  await page.getByRole('navigation', { name: 'Note library', exact: true }).getByRole('button', { name: `Open ${NOTE}`, exact: true }).click();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('.writing-panel')).not.toHaveAttribute('inert', '');
  await expect(page.locator('#writing-title')).toHaveValue(NOTE);
});

test('a long title wraps, preserves rename keyboard behavior and leaves prose close to metadata', async ({ page }) => {
  await open(page, 1100); await create(page);
  const title = page.getByRole('textbox', { name: 'Note title', exact: true });
  const value = 'An ending makes room for an answer and another question worth returning to';
  await title.fill(value); await title.press('Enter');
  await expect(title).toHaveValue(value);
  const size = await title.evaluate(element => {
    const style = getComputedStyle(element);
    return { height: element.clientHeight, line: parseFloat(style.lineHeight), scroll: element.scrollHeight };
  });
  expect(size.height).toBeGreaterThan(size.line * 1.8);
  expect(size.scroll).toBeLessThanOrEqual(size.height + 2);
  await title.fill('A cancelled title'); await title.press('Escape');
  await expect(title).toHaveValue(value);
  const gap = await page.evaluate(() => document.querySelector('.cm-content')!.getBoundingClientRect().top - document.querySelector('details.note-properties > summary')!.getBoundingClientRect().bottom);
  expect(gap).toBeLessThan(50);
});

test('the comment response is at least as prominent as its quoted context', async ({ page }) => {
  await open(page); await create(page);
  const sizes = await page.locator('.capture').first().evaluate(card => ({ quote: parseFloat(getComputedStyle(card.querySelector('.capture-quote')!).fontSize), response: parseFloat(getComputedStyle(card.querySelector('.capture-note')!).fontSize) }));
  expect(sizes.response).toBeGreaterThanOrEqual(14);
  expect(sizes.response).toBeGreaterThanOrEqual(sizes.quote);
});

test('routine vault saves keep the header stable and expose details only on demand', async ({ page }) => {
  await open(page); await create(page);
  const before = await page.locator('.bar-context').boundingBox();
  await page.getByRole('button', { name: 'Save to vault', exact: true }).click();
  const feedback = page.locator('.vault-feedback');
  await expect(feedback.locator('summary')).toHaveText('Last vault save succeeded');
  const after = await page.locator('.bar-context').boundingBox();
  expect(after!.x).toBe(before!.x);
  await expect(page.locator('.notebook-bar')).not.toContainText('unchanged');
  await expect(feedback.locator('p')).not.toBeVisible();
  await feedback.locator('summary').click();
  await expect(feedback.locator('p')).toContainText('unchanged');
});

test('manual edits do not present a previous vault save as current durability', async ({ page }) => {
  await open(page); await create(page);
  await page.getByRole('button', { name: 'Save to vault', exact: true }).click();
  await expect(page.locator('.vault-feedback summary')).toBeVisible();
  const menu = page.locator('.view-menu');
  await menu.locator('summary').click();
  await menu.getByRole('button', { name: 'Manual', exact: true }).click();
  await menu.locator('summary').click();
  await page.getByRole('textbox', { name: 'Markdown note', exact: true }).fill('Only the browser has this newer revision.');
  await expect(page.locator('.vault-feedback summary')).toHaveText('Last vault save succeeded');
});

test('a delayed vault response is labelled as a past save, not the newer document', async ({ page }) => {
  await open(page); await create(page);
  const menu = page.locator('.view-menu');
  await menu.locator('summary').click();
  await menu.getByRole('button', { name: 'Manual', exact: true }).click();
  await menu.locator('summary').click();
  let release: (() => void) | undefined;
  await page.route('**/api/vault', route => {
    if (route.request().method() !== 'POST') return route.fulfill({ json: { changes: [] } });
    return new Promise<void>(resolve => {
      expect(route.request().postDataJSON().notes.find((note: { title: string }) => note.title === 'Untitled').body).toBe('');
      release = () => { void route.fulfill({ json: { created: [], written: [], removed: [], skipped: [], conflicts: [] } }).then(resolve); };
    });
  });
  await page.locator('.bar-icon[aria-label="Save to vault"]').click();
  await expect.poll(() => !!release).toBe(true);
  const body = page.getByRole('textbox', { name: 'Markdown note', exact: true });
  await body.fill('New writing while the previous snapshot is saving.');
  release!();
  await expect(page.locator('.vault-feedback summary')).toHaveText('Last vault save succeeded');
  await expect(body).toContainText('New writing while the previous snapshot is saving.');
});

test('vault failures remain visible while preserving the browser draft', async ({ page }) => {
  await open(page); await create(page);
  const body = page.getByRole('textbox', { name: 'Markdown note', exact: true });
  await body.fill('A draft that must survive a vault error.');
  await page.route('**/api/vault', route => route.request().method() === 'POST' ? route.fulfill({ status: 500, json: { error: 'unavailable' } }) : route.fulfill({ json: { changes: [] } }));
  await page.getByRole('button', { name: 'Save to vault', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Could not save to the vault');
  await expect(body).toContainText('A draft that must survive a vault error.');
});
