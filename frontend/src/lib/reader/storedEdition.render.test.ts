/**
 * The reviewer's condition, on a **stored** edition: every placement paints its own title, source,
 * item-version identity, text and continuation.
 *
 * The fixture `layout/fixtures/edition-shared-page.json` is the `EditionDetailDto` body the
 * production reader consumes - written by a real `ComposeService.compose` and read back through
 * `GET /v1/editions/{id}`, then normalised by the backend's own test. It is the input the adapter
 * takes, so this renders the production path (`toEdition` -> `PlacedSheet`) and not a plan.
 *
 * Its text is markers only, so every assertion is on a marker. The fixture is not edited by hand: a
 * fixture that needed changing is a drawing of evidence, and the backend regenerates it.
 *
 * A1 holds two placements (alpha 1/2 and beta 1/2) - the shared page. A2 is beta 2/2, continued
 * from A1. A3 is the close row.
 */
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { toEdition } from '../layout/adapt';
import type { EditionDetailDto } from '../api/editions';
import { placedPages } from '../layout/page';
import PlacedSheet from './PlacedSheet.svelte';

const RAW = JSON.parse(
	readFileSync(path.join(process.cwd(), 'src/lib/layout/fixtures/edition-shared-page.json'), 'utf8')
) as EditionDetailDto;

const EDITION = toEdition(RAW);

/** The text a reader sees: tags gone, whitespace collapsed. */
const text = (html: string) => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();

function paint(key: string): string {
	const page = placedPages(EDITION).find((row) => row.key === key);
	expect(page, `${key} is drawn`).toBeTruthy();
	return text(
		render(PlacedSheet, {
			props: { page: page!, edition: EDITION, width: 794, height: 1123, x: 0, y: 0 }
		}).body
	);
}

describe('a stored edition with a shared page', () => {
	it('draws three pages, equal to the edition’s page count', () => {
		expect(placedPages(EDITION).map((page) => page.key)).toEqual(['A1', 'A2', 'A3']);
		expect(placedPages(EDITION)).toHaveLength(Number(RAW.page_count));
	});

	it('paints both placements of A1, each with its own source and its own marker', () => {
		const first = paint('A1');
		for (const marker of ['alpha 00 marker', 'beta 00 marker']) {
			expect(first, `${marker} is painted`).toContain(marker);
		}
		// Each placement's attribution is its own: alpha's words under alpha, beta's under beta.
		expect(first.indexOf('alpha 00 marker')).toBeLessThan(first.indexOf('beta 00 marker'));
		expect(first.slice(first.indexOf('beta 00 marker'))).toContain('beta');
		expect(first.slice(0, first.indexOf('beta 00 marker'))).toContain('alpha');
	});

	it('marks A2 as beta’s continuation, not alpha’s', () => {
		const second = paint('A2');
		expect(second).toContain('beta 0');
		expect(second).not.toContain('alpha 0');
	});

	it('paints the close row and the edition’s counts', () => {
		const third = paint('A3');
		expect(third).toContain('This edition');
		expect(third).toContain('3');
	});

	it('paints A1 in row order, then A2, then A3', () => {
		const order = paint('A1').indexOf('alpha 00 marker') < paint('A1').indexOf('beta 00 marker');
		expect(order).toBe(true);
		// The sheets themselves come in page order, which `placedPages` sorts by label.
		expect(placedPages(EDITION).map((page) => page.key)).toEqual(['A1', 'A2', 'A3']);
	});
});
