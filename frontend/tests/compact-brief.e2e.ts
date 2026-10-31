import { expect, test } from '@playwright/test';

// One page row of the printed grid at the default type scale.
const ROW = 26;

// These are real solve() placements, not hand-authored [8,4] coordinates.
// backend/tests/test_in_brief_rail.py verifies the fixture regenerates exactly.
test('a composed front page has a labeled, compact italic rail beside the lead', async ({ page, baseURL }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.setViewportSize({ width: 1600, height: 1200 });
	await page.goto('/papers/compact/editions/1', { waitUntil: 'networkidle' });
	await page.evaluate(() => document.fonts.ready);

	const result = await page.evaluate(() => {
		const sheet = document.querySelector<HTMLElement>('.placed-sheet[data-page="A1"]')!;
		const scale = sheet.getBoundingClientRect().height / sheet.offsetHeight;
		const rect = (el: HTMLElement) => {
			const r = el.getBoundingClientRect();
			return { left: r.left / scale, top: r.top / scale, right: r.right / scale, bottom: r.bottom / scale };
		};
		const cells = [...sheet.querySelectorAll<HTMLElement>('[data-item]')];
		const lead = cells.find((cell) => !cell.classList.contains('rail'))!;
		const label = sheet.querySelector<HTMLElement>('.block-label')!;
		return {
			lead: rect(lead),
			label: { text: label?.textContent?.trim(), box: label ? rect(label) : null },
			rail: cells.filter((cell) => cell.classList.contains('rail')).map((cell) => {
				const box = rect(cell);
				const body = cell.querySelector<HTMLElement>('.brief-body')!;
				const bottom = Math.max(...[...cell.querySelectorAll<HTMLElement>('*')].map((el) => rect(el).bottom));
				return {
					box, slack: box.bottom - bottom,
					compact: cell.classList.contains('compact-brief'),
					size: getComputedStyle(body).fontSize,
					italic: getComputedStyle(body).fontStyle,
					pointer: cell.querySelector('[data-goto]')?.textContent?.trim()
				};
			})
		};
	});

	expect(result.label.text).toBe('In Brief');
	expect(result.rail).toHaveLength(3);
	expect(result.label.box!.top).toBeGreaterThanOrEqual(result.lead.top);
	expect(result.label.box!.bottom).toBeLessThanOrEqual(result.rail[0].box.top);
	expect(result.label.box!.left).toBeGreaterThan(result.lead.right);
	for (const entry of result.rail) {
		expect(entry.box.left).toBeGreaterThan(result.lead.right);
		expect(entry.compact).toBe(true);
		expect(entry.size).toBe('13px');
		expect(entry.italic).toBe('italic');
		expect(entry.pointer).toMatch(/Full story on page/);
		// The solver reserves whole page rows from the font's line box, so the same copy
		// resolves to one more or fewer rows when the font stack does (Linux vs macOS).
		// One row either way is that class; a brief that spills a paragraph still fails.
		expect(entry.slack, 'the brief neither overflows nor empties a page row').toBeGreaterThan(-ROW);
		expect(entry.slack, 'a compact brief leaves less than one page row empty').toBeLessThan(ROW);
	}
	for (let i = 1; i < result.rail.length; i++) {
		expect(result.rail[i].box.top).toBeCloseTo(result.rail[i - 1].box.bottom, 0);
	}
});
