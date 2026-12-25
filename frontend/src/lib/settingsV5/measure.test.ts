import { describe, expect, it } from 'vitest';
import type { DeskDraft } from './deskChoices';
import { ROOM_WEIGHT, roomMeasure, sectionOrders } from './measure';

const desk = (id: string, extra: Partial<DeskDraft> = {}): DeskDraft => ({
	id, name: id, room: 'usual', hidden: false, defaultHidden: false, parent: null, ...extra
});

describe('room measure', () => {
	it('weights less, usual and more as 1, 2 and 3 and shares the whole among shown sections', () => {
		const m = roomMeasure([desk('a', { room: 'less' }), desk('b'), desk('c', { room: 'more' })]);
		expect(ROOM_WEIGHT).toEqual({ less: 1, usual: 2, more: 3 });
		expect(m.total).toBe(6);
		expect(m.shown).toBe(3);
		expect(m.segments.map((s) => [s.id, s.weight, s.share])).toEqual([
			['a', 1, 1 / 6],
			['b', 2, 2 / 6],
			['c', 3, 3 / 6]
		]);
		expect(m.hiddenDesks).toEqual([]);
		expect(m.rooms).toEqual({ less: 1, usual: 1, more: 1 });
	});

	it('holds hidden sections on the shelf and out of the measure', () => {
		const m = roomMeasure([desk('a'), desk('b', { hidden: true }), desk('c', { hidden: true, defaultHidden: true })]);
		expect(m.total).toBe(2);
		expect(m.shown).toBe(1);
		expect(m.segments.map((s) => s.id)).toEqual(['a']);
		expect(m.hiddenDesks.map((s) => s.id)).toEqual(['b', 'c']);
	});

	it('adds a branch to its parent segment and keeps child weights', () => {
		const m = roomMeasure([desk('news'), desk('science', { parent: 'news', room: 'more' }), desk('anime')]);
		expect(m.total).toBe(7);
		expect(m.segments.map((s) => [s.id, s.weight])).toEqual([
			['news', 5],
			['anime', 2]
		]);
		expect(m.segments[0].children.map((c) => [c.id, c.weight])).toEqual([['science', 3]]);
		expect(m.segments[0].share).toBe(5 / 7);
	});

	it('promotes a visible child of a hidden parent and keeps order', () => {
		const m = roomMeasure([desk('news', { hidden: true }), desk('science', { parent: 'news' }), desk('anime')]);
		expect(m.segments.map((s) => s.id)).toEqual(['science', 'anime']);
		expect(m.hiddenDesks.map((s) => s.id)).toEqual(['news']);
	});

	it('handles a paper with nothing shown without dividing by zero', () => {
		const m = roomMeasure([desk('a', { hidden: true })]);
		expect(m.total).toBe(0);
		expect(m.shown).toBe(0);
		expect(m.segments).toEqual([]);
	});

	it('numbers print order from the draft and follows moves', () => {
		const rows = [desk('news'), desk('science', { parent: 'news' }), desk('anime')];
		expect(sectionOrders(rows)).toEqual({ news: 1, science: 2, anime: 3 });
		expect(sectionOrders([rows[2], rows[0], rows[1]])).toEqual({ anime: 1, news: 2, science: 3 });
	});

	it('carries no page numbers', () => {
		const m = roomMeasure([desk('a')]);
		expect(Object.keys(m)).not.toContain('pages');
		expect(JSON.stringify(m)).not.toMatch(/page/i);
	});
});
