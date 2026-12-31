import { render } from 'svelte/server';
	import { describe, expect, it } from 'vitest';

	import ShelfTree from './ShelfTree.svelte';
	import type { SectionRow } from './types';

	const sections: SectionRow[] = [
		{ id: 'world', name: 'World', parent: null, room: 'usual', hidden: false, position: 2 },
		{ id: 'news', name: 'News', parent: null, room: 'usual', hidden: false, position: 0 },
		{ id: 'science', name: 'Science', parent: 'news', room: 'usual', hidden: false, position: 0 },
		{ id: 'dev-sub', name: 'Device sub', parent: 'news', room: 'usual', hidden: false, position: null }
	];

	const props = {
		sections,
		counts: new Map([['news', 2]]),
		clothOf: () => 'news',
		selectedId: 'news',
		openIds: new Set(['news']),
		onSelect: () => {},
		onToggleOpen: () => {},
		onDropSection: () => {},
		onReorderSection: () => {},
		deviceIds: new Set(['dev-sub'])
	};

	describe('ShelfTree section reorder affordances', () => {
		it('renders a grip for persisted section rows and orders sections by position', () => {
			const html = render(ShelfTree, { props }).body;
			expect(html).toContain('aria-label="Reorder News"');
			expect(html).toContain('aria-label="Reorder World"');
			expect(html).toContain('aria-label="Reorder Science"');
			expect(html).not.toContain('aria-label="Reorder Device sub"');
			expect(html.indexOf('data-desk="news"')).toBeLessThan(html.indexOf('data-desk="world"'));
		});

		it('renders a polite live region and keyboard instructions for the grip', () => {
			const html = render(ShelfTree, { props }).body;
			expect(html).toContain('role="status"');
			expect(html).toContain('aria-live="polite"');
			expect(html).toContain('reorder-hint');
			expect(html).toMatch(/press Enter to pick up/i);
		});

		it('omits reorder grips when no reorder callback is supplied', () => {
			const html = render(ShelfTree, { props: { ...props, onReorderSection: undefined } }).body;
			expect(html).not.toContain('aria-label="Reorder News"');
		});
	});
