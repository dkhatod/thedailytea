import { expect, type Locator, type Page } from '@playwright/test';

const LAYERS = '.reader-surface, .empty-edition, .edition-fallback';

/**
 * The edition layer a reader actually sees: the camera, the legacy paper, or the
 * no-JS fallback. The hidden A4 print copy repeats story ids and copy, so an
 * unscoped locator matches both. This fails if zero or several layers are shown.
 */
export async function visibleEdition(page: Page): Promise<Locator> {
	const layer = page.locator(LAYERS).filter({ visible: true });
	await expect(layer, 'exactly one visible edition layer').toHaveCount(1);
	return layer;
}
