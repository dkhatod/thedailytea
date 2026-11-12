import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';

/**
 * The composed-edition slice: a **production adapter document** drawn by the production reader.
 *
 * What is on trial is the seam, not the composition. Two documents are available, and the file says
 * which one each test draws:
 *
 * - **The tracked fixture.** `edition-shared-page.json` is the `EditionDetailDto` body of a real
 *   `ComposeService.compose` (`composer_version: "intent/1"`), normalised and bound to the endpoint
 *   by `backend/tests/test_compose_intent_fixture.py::test_the_reader_fixture_is_the_api_body`. Four
 *   pages, two stories, invented marker text.
 * - **The generated mixed day.** `generate_mixed_day_dto.py` (this folder) builds the day from
 *   `scripts/slice/fixtures/mixed-day.json` through the production adapter — `plan_material.material`
 *   → `plan_shapes` → `build_intent` → `surface_plan` → `plan_rows.placements_and_rows` →
 *   `item_entry` → `EditionDetailResponse` — and records the revision, the sha256 of every input and
 *   of every production module it imported, and the output's own sha256. It runs only when
 *   `READER_SLICE_MIXED_DAY_DTO` names the directory it wrote, so nothing in the collected suite
 *   depends on it.
 *
 * **What this is not.** Not a live reopen of a stored edition (the API is a mock), not a claim about
 * how the paper reads, and not a collision test: it reports overflow — content taller than the rows
 * the composer charged, and a grid taller than the sheet — not the overlay a reader would see.
 *
 * Every variant runs the same walk. Per `.placed-sheet`: the grid's `scrollHeight` against its
 * `clientHeight` (a row the composer charged can be taller than the page), then per `[data-item]`
 * cell, content taller or wider than the cell, and any descendant crossing the cell's bottom or
 * right edge. That walk is `tests/page-geometry.e2e.ts`'s, plus the sheet-level check the mixed day
 * needs: without it a cell spanning 42 rows on a 39-row page leaves the *sheet* short while every
 * individual cell still contains its own ink.
 *
 * Setup failures are named as setup failures. A page that did not draw, an API that served other
 * bytes, or a missing generated document fails before the detector runs, so a dead server can never
 * be reported as "the fault was caught".
 */

const API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;
const FIXTURE = path.join(process.cwd(), 'src/lib/layout/fixtures/edition-shared-page.json');

interface SliceEdition {
	number: number;
	id: string;
	variant: string;
}

interface SliceProvenance {
	revision?: string;
	revision_subject?: string;
	inputs?: Record<string, string>;
	production_modules?: Record<string, string | null>;
	output?: { file?: string; sha256?: string; facts?: Record<string, unknown> };
}

interface SliceIndex {
	profile: string;
	source: string;
	sha256: string;
	editions: SliceEdition[];
	mixed_day:
		| {
				available: true;
				profile: string;
				edition: SliceEdition;
				sha256: string;
				provenance: SliceProvenance | null;
		  }
		| { available: false; reason: string };
}

/** The slice documents' identity, from the API that serves them. A setup failure throws here. */
async function sliceIndex(): Promise<SliceIndex> {
	let response: Response;
	try {
		response = await fetch(`${API}/__slice`);
	} catch (error) {
		throw new Error(
			`setup: the fake API at ${API} did not answer /__slice (${(error as Error).message}); ` +
				'the slice cannot think it measured anything without it'
		);
	}
	if (!response.ok) {
		throw new Error(`setup: GET ${API}/__slice answered ${response.status}, not 200`);
	}
	return (await response.json()) as SliceIndex;
}

/** The sha256 of the tracked document on disk, so a run can say which bytes it drew. */
function onDiskSha(): string {
	return createHash('sha256').update(readFileSync(FIXTURE)).digest('hex');
}

type Variant = 'control' | 'fault' | 'mixed-day';

interface Opened {
	problems: string[];
	sheets: number;
	cells: number;
}

/**
 * Draw one variant and walk it.
 *
 * `expected` is stated by the caller, never inferred from what the page happens to show: a run that
 * derived its expectation from the drawing could not notice a sheet going missing. The mixed-day
 * variant instead binds its counts to the generator's own record (see the test below).
 */
async function openSlice(
	page: Page,
	baseURL: string | undefined,
	variant: Variant,
	expected: { sheets: number; cells: number }
): Promise<Opened> {
	const index = await sliceIndex();
	const mixed = index.mixed_day;

	if (variant === 'mixed-day') {
		// A missing document is a setup failure, not a clean page and not a skip.
		if (!mixed.available) {
			throw new Error(
				`setup: no generated mixed-day document was supplied (${mixed.reason}). Run ` +
					'`harness-local/agent-workflow/evidence/reader-slice/generate_mixed_day_dto.py` and ' +
					'pass its directory as READER_SLICE_MIXED_DAY_DTO.'
			);
		}
		const recorded = mixed.provenance?.output?.sha256;
		expect(recorded, 'setup: the generated document records its own sha256').toBeTruthy();
		expect(mixed.sha256, 'setup: the bytes served are the bytes the generator recorded').toBe(
			recorded
		);
		console.log(
			`slice mixed-day: ${mixed.provenance?.revision?.slice(0, 12)} ` +
				`${mixed.provenance?.revision_subject} · document sha256 ${mixed.sha256}`
		);
	} else {
		const entry = index.editions.find((one) => one.variant === variant);
		expect(entry, `setup: the fake API lists a ${variant} edition`).toBeTruthy();
		const served = index.sha256;
		const disk = onDiskSha();
		expect(served, `setup: served document sha256, from ${index.source}`).toBe(disk);
		console.log(`slice ${variant}: ${index.source} sha256 ${served}`);
	}

	const resolved =
		variant === 'mixed-day' && mixed.available
			? { profile: mixed.profile, edition: mixed.edition }
			: {
					profile: index.profile,
					edition: index.editions.find((one) => one.variant === variant)!
				};

	await page.context().addCookies([{ name: 'tdt_session', value: 'slice', url: baseURL! }]);
	await page.setViewportSize({ width: 1600, height: 1200 });
	const response = await page.goto(
		`/papers/${resolved.profile}/editions/${resolved.edition.number}`,
		{ waitUntil: 'networkidle' }
	);
	// A 500, a redirect to /login, or a dev server that never came up lands here, before the walk.
	expect(response?.status(), 'setup: the edition route answered 200').toBe(200);

	const sheets = await page.locator('.placed-sheet').count();
	// A flow-layout page, a blank page or a failed render draws zero `.placed-sheet`, and an empty
	// finding list from zero sheets is not a pass.
	expect(sheets, `setup: the placed reader drew the ${expected.sheets} sheets expected`).toBe(
		expected.sheets
	);

	const walk = await page.evaluate(() => {
		const problems: string[] = [];
		let cells = 0;
		for (const sheet of document.querySelectorAll<HTMLElement>('.placed-sheet')) {
			const pageKey = sheet.dataset.page ?? '?';
			// The sheet itself: a row the composer charged can be taller than the page it was
			// charged on, and `.placed-sheet` clips. No cell-level check can see this, because each
			// cell still contains its own ink.
			const grid = sheet.querySelector<HTMLElement>('.grid');
			if (grid && grid.scrollHeight > grid.clientHeight + 1) {
				problems.push(
					`${pageKey} sheet: the grid is ${grid.scrollHeight - grid.clientHeight}px taller than the sheet`
				);
			}
			for (const cell of sheet.querySelectorAll<HTMLElement>('[data-item]')) {
				cells += 1;
				const label = `${pageKey} ${cell.dataset.item}`;
				if (cell.scrollHeight > cell.clientHeight + 1) {
					problems.push(
						`${label}: content is ${cell.scrollHeight - cell.clientHeight}px taller than its cell`
					);
				}
				if (cell.scrollWidth > cell.clientWidth + 1) {
					problems.push(
						`${label}: content is ${cell.scrollWidth - cell.clientWidth}px wider than its cell`
					);
				}
				const box = cell.getBoundingClientRect();
				for (const child of cell.querySelectorAll<HTMLElement>('*')) {
					const rect = child.getBoundingClientRect();
					if (rect.height === 0) continue;
					if (rect.bottom > box.bottom + 1) {
						problems.push(`${label}: ${child.tagName.toLowerCase()} crosses the bottom of its cell`);
					}
					if (rect.right > box.right + 1) {
						problems.push(`${label}: ${child.tagName.toLowerCase()} crosses the right edge of its cell`);
					}
				}
			}
		}
		return { problems, cells };
	});

	// Zero cells means the walk saw nothing.
	expect(walk.cells, `setup: the walk measured the ${expected.cells} placements expected`).toBe(
		expected.cells
	);
	return { problems: walk.problems, sheets, cells: walk.cells };
}

test('the stored document keeps every block inside the rows the composer charged', async ({
	page,
	baseURL
}) => {
	const { problems } = await openSlice(page, baseURL, 'control', { sheets: 4, cells: 5 });
	// **This is the claim, and it is red.** The rows the production adapter wrote charge the body and
	// nothing above it (`backend/app/services/plan_rows.py:43-57`), while the sheet draws the
	// attribution, headline, deck, byline and jump line inside the same span. The finding list is in
	// the run report; the assertion is not loosened to accommodate it, because loosening it is how
	// the defect stops being visible.
	expect(problems, 'control: no block leaves its cell on the document as stored').toEqual([]);
});

/** The px by which a named cell reports its content taller than its cell, or 0 when it fits. */
function taller(problems: string[], cell: string): number {
	const prefix = `${cell}: content is `;
	const found = problems.find((one) => one.startsWith(prefix));
	if (!found) return 0;
	const value = /content is (\d+)px taller/.exec(found);
	return value ? Number(value[1]) : 0;
}

test('the same walk reports a row cut below what the composer charged', async ({ page, baseURL }) => {
	// A differential, not a bare "found something": the control document already overflows, so
	// `problems.length > 0` would be true with the fault switched off and would prove nothing. What
	// must be true is that cutting A1's lead from six rows to one makes *that* cell report a much
	// larger overflow than the same cell reports on the document as stored.
	const control = await openSlice(page, baseURL, 'control', { sheets: 4, cells: 5 });
	const fault = await openSlice(page, baseURL, 'fault', { sheets: 4, cells: 5 });

	const lead = 'A1 version-alpha:0';
	const before = taller(control.problems, lead);
	const after = taller(fault.problems, lead);
	console.log(`slice ${lead}: control ${before}px over, fault ${after}px over`);
	// **The premise moved with the defect, and it is the only line that did.** It used to read
	// `expect(before).toBeGreaterThan(0)` — "the control document already overflows this cell" —
	// which was true only while `plan_rows.py` charged less than the sheet drew. The control now
	// fits, so the differential is stated as what it always meant: the same cell, the same walk,
	// one row cut, and a finding that the unfaulted document does not have.
	expect(before, 'setup: the control document fits the cell this fault mutates').toBe(0);
	expect(
		after - before,
		`fault: cutting six rows to one must add more than 100px of overflow on ${lead}; ` +
			`control ${before}px, fault ${after}px`
	).toBeGreaterThan(100);

	// Nothing the control already reported may vanish from a *cell*: a detector that trades one
	// cell's findings for another's is not measuring the fault. Compared per cell, not per string —
	// the px in a finding legitimately changes when the row does.
	const cells = (list: string[]) => [...new Set(list.map((one) => one.split(': ')[0]))].sort();
	expect(
		cells(fault.problems),
		'fault: every cell the control reported is still reported'
	).toEqual(expect.arrayContaining(cells(control.problems)));
});

test('the generated mixed day keeps every block inside the rows the composer charged', async ({
	page,
	baseURL
}) => {
	// The same claim as the control above, on a document no hand wrote: `mixed-day.json` through the
	// production adapter, at a recorded revision. Its counts come from the generator's own record, so
	// a sheet the reader drops is a disagreement with the provenance rather than a number this test
	// invented.
	const index = await sliceIndex();
	if (!index.mixed_day.available) {
		throw new Error(
			`setup: no generated mixed-day document was supplied (${index.mixed_day.reason}). Run ` +
				'`harness-local/agent-workflow/evidence/reader-slice/generate_mixed_day_dto.py` and pass ' +
				'its directory as READER_SLICE_MIXED_DAY_DTO.'
		);
	}
	const facts = index.mixed_day.provenance?.output?.facts ?? {};
	console.log(`slice mixed-day facts: ${JSON.stringify(facts)}`);
	const { problems } = await openSlice(page, baseURL, 'mixed-day', {
		sheets: Number(facts.pages_with_rows),
		cells: Number(facts.item_rows)
	});
	expect(problems, 'mixed-day: no block leaves its cell on the generated document').toEqual([]);
});
