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
 * **Four sheets, and the count is the paper's, not this file's.** The composition gained an index
 * sheet (`90a7bdac`) and a close row (`75cc914f`), so the paper this fixture draws is A1, A2, A3,
 * A4 where it used to be three: A1 holds two placements (alpha 1/1 and beta 1/2) - the shared page
 * - A2 is beta 2/2 continued from A1, A3 states the edition's contents, and A4 is the close row.
 * Nothing was loosened to follow it: every fact the three-sheet version asserted is still asserted,
 * and the two sheets it never had are asserted too.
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
	it('draws four pages, equal to the edition’s page count', () => {
		expect(placedPages(EDITION).map((page) => page.key)).toEqual(['A1', 'A2', 'A3', 'A4']);
		// The edition counts the sheets it carries rows for, and the plan states a sheet for each of
		// them: the index sheet and the close row are rows like any other (`TASK-DK0340`).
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

	it('paints A3 as the edition’s contents, not a story', () => {
		const third = paint('A3');
		expect(third).toContain('Inside this edition');
		// Both printed pieces, each with the page the plan says it opens on: the listing is the
		// plan's own record (`contents.attach`), written to a row by `plan_rows.index_page`.
		expect(third).toContain('alpha story 0');
		expect(third).toContain('beta story 1');
		expect(third).toMatch(/\b1\b.*alpha story 0/);
		// **A1, not A2.** A1 is a shared sheet: it opens alpha at the top and hands beta its
		// opening at the foot, so beta's listing names the page whose region prints its title. The
		// record was read from each page's own `segment` and named the page beta's *continuation*
		// began on — one late, for every folio after the lead (`TASK-DK0347`).
		expect(third).toMatch(/\b1\b.*beta story 1/);
		// A contents sheet prints no story: the markers live on the sheets they belong to.
		expect(third).not.toContain('marker');
	});

	it('paints the close row and the edition’s counts', () => {
		const fourth = paint('A4');
		expect(fourth).toContain('This edition');
		expect(fourth).toContain('3');
		expect(fourth).toContain('7 source blocks');
		expect(fourth).not.toContain('marker');
	});

	it('paints A1 in row order, then A2, then A3, then A4', () => {
		const order = paint('A1').indexOf('alpha 00 marker') < paint('A1').indexOf('beta 00 marker');
		expect(order).toBe(true);
		// The sheets themselves come in page order, which `placedPages` sorts by label.
		expect(placedPages(EDITION).map((page) => page.key)).toEqual(['A1', 'A2', 'A3', 'A4']);
	});
});

describe('an edition composed before the index sheet existed', () => {
	/**
	 * The same paper with the index row taken out and the close moved back a sheet: what the reader
	 * received from a compose that spent three. The reader draws the sheets its rows name, so the
	 * four-sheet fixture above must not have taught it to expect four.
	 */
	const older = toEdition({
		...RAW,
		page_count: 3,
		items: RAW.items
			.filter((item) => !item.display?.index)
			.map((item) => (item.page === 'A4' ? { ...item, page: 'A3' } : item))
	} as EditionDetailDto);

	it('still paints three pages, in order', () => {
		expect(placedPages(older).map((page) => page.key)).toEqual(['A1', 'A2', 'A3']);
		expect(placedPages(older)).toHaveLength(3);
	});

	it('paints the close row on A3, where its own folio says it is', () => {
		const page = placedPages(older).find((row) => row.key === 'A3');
		expect(page, 'A3 is drawn').toBeTruthy();
		const painted = text(
			render(PlacedSheet, {
				props: { page: page!, edition: older, width: 794, height: 1123, x: 0, y: 0 }
			}).body
		);
		expect(painted).toContain('This edition');
		expect(painted).not.toContain('Inside this edition');
	});
});
