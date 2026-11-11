import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Masthead from './Masthead.svelte';

/**
 * The nameplate and the dateline, from the DOM the server prints.
 *
 * Two declarations decided here, both measured in
 * `docs/studies/image-and-masthead-evidence.md`:
 *
 *  - the nameplate's size. `--reader-leading` is a line-height *multiplier* (`1.5`), so
 *    `calc(var(--reader-leading, 22.5px) * 2)` was an invalid length and the browser's 16px won;
 *    the nameplate printed at 16px on the sheet and 45px on the index sheet.
 *  - the date. No plan states one, and the edition said `1970-01-01` on every front: a date the
 *    reader would take for the paper's. No date prints now.
 */
function head(props: { localDate: string }) {
	const body = render(Masthead, {
		props: {
			paperName: 'The Daily Tea',
			number: 1,
			label: 'A1',
			stories: 4,
			sources: 3,
			...props
		}
	}).body;
	const h1 = /<h1[^>]*>/.exec(body)?.[0] ?? '';
	const font = /font-size:\s*([^";]+)/.exec(h1)?.[1]?.trim() ?? '';
	return { body, font };
}

describe('the masthead', () => {
	it('sets the nameplate at twice the leading, as a real length', () => {
		// 1.5 x 15px = 22.5px of leading, so the nameplate is 45px — and the fallback for a surface
		// with no reader variables (the index sheet) gives the same number.
		expect(head({ localDate: '' }).font).toBe(
			'calc(var(--reader-leading, 1.5) * var(--reader-size, 15px) * 2)'
		);
		expect(head({ localDate: '' }).font).not.toMatch(/22\.5px/);
	});

	it('prints the date an edition states', () => {
		const { body } = head({ localDate: '2026-11-11' });
		expect(body).toContain('<time datetime="2026-11-11"');
		expect(body).toContain('Wednesday, November 11, 2026');
	});

	it('prints no date at all when the edition states none', () => {
		const { body } = head({ localDate: '' });
		expect(body).not.toContain('<time');
		expect(body).not.toContain('1970');
		// The bar still names the paper's extent: the dateline is absent, not the whole line.
		expect(body).toContain('No. 1');
	});
});
