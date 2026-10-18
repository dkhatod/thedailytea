import { describe, expect, it } from 'vitest';
import { contentsOf } from './contents';
import type { EditionItem, Placement } from '../layout/types';
import type { DrawnPage, PlacedItem } from '../layout/page';

function placed(title: string | null, sectionKey: string, position: number, part = 1): PlacedItem {
	return {
		item: { title, sectionKey, position } as EditionItem,
		placement: { part, row: position, col: 0 } as Placement
	};
}

function page(key: string, items: PlacedItem[]): DrawnPage {
	return {
		key,
		sectionKey: items[0]?.item.sectionKey ?? '',
		items,
		mastheadRows: key.endsWith('1') ? 6 : 0,
		sectionStart: key.endsWith('1')
	};
}

describe('the contents list', () => {
	const pages = [
		page('A1', [placed('Local model beats frontier', 'front', 0), placed('Postgres 18 one-line win', 'front', 1)]),
		page('A2', [placed('Local model beats frontier', 'front', 0, 2), placed('A database for your desk', 'front', 1)]),
		page('B1', [placed('Rust rewrite saves 40ms', 'wire', 0), placed(null, 'wire', 1)])
	];

	it('lists stories in reading order', () => {
		expect(contentsOf(pages).flatMap((s) => s.entries.map((e) => e.title))).toEqual([
			'Local model beats frontier',
			'Postgres 18 one-line win',
			'A database for your desk',
			'Rust rewrite saves 40ms'
		]);
	});

	it('does not list a continuation as its own story', () => {
		const front = contentsOf(pages).find((s) => s.sectionKey === 'front');
		expect(front?.entries).toHaveLength(3);
	});

	it('skips an item that has no title', () => {
		const wire = contentsOf(pages).find((s) => s.sectionKey === 'wire');
		expect(wire?.entries.map((e) => e.title)).toEqual(['Rust rewrite saves 40ms']);
	});

	it('groups by section and names its letter', () => {
		const sections = contentsOf(pages);
		expect(sections.map((s) => s.sectionKey)).toEqual(['front', 'wire']);
		expect(sections.map((s) => s.letter)).toEqual(['A', 'B']);
	});

	it('points at the page that carries the story', () => {
		const front = contentsOf(pages).find((s) => s.sectionKey === 'front');
		expect(front?.entries.map((e) => e.page)).toEqual(['A1', 'A1', 'A2']);
	});

	it('gives every entry a stable key for read state', () => {
		const keys = contentsOf(pages).flatMap((s) => s.entries.map((e) => e.key));
		expect(new Set(keys).size).toBe(keys.length);
		expect(keys[0]).toBe('A1:0');
	});

	it('returns nothing for an edition with no placement', () => {
		expect(contentsOf([])).toEqual([]);
	});
});
