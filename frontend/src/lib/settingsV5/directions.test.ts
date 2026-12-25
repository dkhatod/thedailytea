import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { ACTIVE_PAPER_DIRECTION, DESK_INK, PAPER_DIRECTIONS, deskInk } from './directions';
import { DESKS } from './generated/styleRows';

const read = (name: string) => readFileSync(new URL(name, import.meta.url), 'utf8');

describe('paper settings directions', () => {
	it('leads with The Primary Construct and keeps the four study directions as data', () => {
		expect(ACTIVE_PAPER_DIRECTION).toBe('primary-construct');
		expect(Object.keys(PAPER_DIRECTIONS)).toEqual([
			'primary-construct',
			'laminated-playroom',
			'safelight-proof',
			'paste-up-manifesto'
		]);
		expect(PAPER_DIRECTIONS['primary-construct'].name).toBe('The Primary Construct');
	});

	it('gives every generated section an ink role and falls back to grey', () => {
		for (const desk of DESKS) expect(Object.keys(DESK_INK)).toContain(desk.id);
		expect(new Set(Object.values(DESK_INK))).toEqual(
			new Set(['red', 'blue', 'yellow', 'green', 'black', 'bronze', 'grey'])
		);
		expect(deskInk('news')).toBe('black');
		expect(deskInk('science')).toBe('blue');
		expect(deskInk('watching')).toBe('red');
		expect(deskInk('long_reads')).toBe('yellow');
		expect(deskInk('practical')).toBe('yellow');
		expect(deskInk('listening')).toBe('green');
		expect(deskInk('more')).toBe('grey');
		expect(deskInk(null)).toBe('grey');
		expect(deskInk('an-unknown-desk')).toBe('grey');
	});
});

describe('direction tokens', () => {
	it('keeps every colour, face and edge in the direction sheet, not the shared surface', () => {
		const surface = read('./settings-surface.css');
		expect(surface).not.toMatch(/#[0-9a-f]{3,8}\b/i);
		expect(surface).not.toMatch(/\brgba?\(/);
		expect(surface).not.toMatch(/font-family:\s*['"]?(Archivo|Inter|Newsreader)/);
	});

	it('declares the primary construct tokens for day and night', () => {
		const tokens = read('./settings-direction.css');
		const required = [
			'--ps-ground',
			'--ps-ink',
			'--ps-ink-2',
			'--ps-ink-3',
			'--ps-sheet',
			'--ps-rule',
			'--ps-font-display',
			'--ps-font-reading',
			'--ps-font-tool',
			'--ps-radius-sheet',
			'--ps-radius-control',
			'--ps-shadow-pop',
			'--ps-focus',
			'--ps-focus-dark',
			'--ps-ground-image',
			'--ps-desk-red-solid',
			'--ps-desk-blue-solid',
			'--ps-desk-yellow-solid',
			'--ps-desk-green-solid',
			'--ps-desk-black-solid',
			'--ps-desk-bronze-solid',
			'--ps-desk-grey-solid'
		];
		for (const token of required) expect(tokens).toContain(token + ':');
		expect(tokens).toContain("[data-paper-direction='primary-construct']");
		expect(tokens).toContain("body[data-time='night'] [data-paper-direction='primary-construct']");
	});
});
