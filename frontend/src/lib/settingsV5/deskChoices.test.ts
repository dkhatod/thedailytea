import { describe, expect, it } from 'vitest';
import { canMove, changedDesks, draftsFrom, move, outlineVisible, payload, type DeskApi } from './deskChoices';

const api = (id: string, extra: Partial<DeskApi> = {}): DeskApi => ({
	desk_id: id, name: id, room: 'usual', hidden: false, position: null,
	default_hidden: false, stated: false, ...extra
});
const ROWS = [api('news'), api('technology'), api('long_reads', { hidden: true, default_hidden: true })];

describe('the section draft', () => {
	it('writes nothing for a paper left as the style has it', () => {
		const { drafts, styleOrder } = draftsFrom(ROWS);
		expect(payload(drafts, styleOrder)).toEqual([]);
		expect(changedDesks(drafts, drafts).size).toBe(0);
	});

	it('writes only the section whose room changed, with no positions', () => {
		const { drafts, styleOrder } = draftsFrom(ROWS);
		const next = drafts.map((row) => (row.id === 'technology' ? { ...row, room: 'more' as const } : row));
		expect(payload(next, styleOrder)).toEqual([
			{ desk_id: 'technology', room: 'more', hidden: false, position: null }
		]);
		expect([...changedDesks(next, drafts)]).toEqual(['technology']);
	});

	it('showing an opt-in section writes it, so the engine opens it', () => {
		const { drafts, styleOrder } = draftsFrom(ROWS);
		const next = drafts.map((row) => (row.id === 'long_reads' ? { ...row, hidden: false } : row));
		expect(payload(next, styleOrder).map((row) => [row.desk_id, row.hidden])).toEqual([['long_reads', false]]);
	});

	it('moving a section writes a position for every section', () => {
		const { drafts, styleOrder } = draftsFrom(ROWS);
		const next = move(drafts, 'technology', -1);
		expect(next.map((row) => row.id)).toEqual(['technology', 'news', 'long_reads']);
		expect(payload(next, styleOrder).map((row) => row.position)).toEqual([0, 1, 2]);
		expect(changedDesks(next, drafts).size).toBe(2);
	});

	it('a saved order reads back as the order, placed sections first', () => {
		const saved = [api('news', { position: 1 }), api('technology', { position: 0 }), api('long_reads')];
		expect(draftsFrom(saved).drafts.map((row) => row.id)).toEqual(['technology', 'news', 'long_reads']);
		expect(draftsFrom(saved).styleOrder).toEqual(['news', 'technology', 'long_reads']);
	});

	it('the ends stay put and an unknown id is a no-op', () => {
		const { drafts } = draftsFrom(ROWS);
		expect(move(drafts, 'news', -1)).toEqual(drafts);
		expect(move(drafts, 'nope', 1)).toEqual(drafts);
	});
});

it('collapses an outline branch without changing its saved visibility or order', () => {
	const rows = draftsFrom([
		{ desk_id: 'news', name: 'News', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false, parent: null },
		{ desk_id: 'world', name: 'World', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false, parent: 'news' },
		{ desk_id: 'anime', name: 'Anime', room: 'usual', hidden: false, position: null, default_hidden: false, stated: false, parent: null }
	]).drafts;
	expect(outlineVisible(rows, new Set(['news'])).map(row => row.id)).toEqual(['news', 'anime']);
	expect(rows.map(row => row.hidden)).toEqual([false, false, false]);
});

it('moves an outline branch together and only across siblings', () => {
	const rows = draftsFrom([api('news'), api('world', { parent: 'news' }), api('tech', { parent: 'news' }), api('anime'), api('watching'), api('youtube', { parent: 'watching' })]).drafts;
	expect(move(rows, 'news', 1).map(row => row.id)).toEqual(['anime', 'news', 'world', 'tech', 'watching', 'youtube']);
	expect(move(rows, 'watching', -1).map(row => row.id)).toEqual(['news', 'world', 'tech', 'watching', 'youtube', 'anime']);
	expect(move(rows, 'world', 1).map(row => row.id)).toEqual(['news', 'tech', 'world', 'anime', 'watching', 'youtube']);
	expect(move(rows, 'tech', 1).map(row => row.id)).toEqual(rows.map(row => row.id));
});


it('disables outline moves at sibling boundaries', () => {
	const rows = draftsFrom([api('news'), api('world', { parent: 'news' }), api('tech', { parent: 'news' }), api('anime')]).drafts;
	expect(canMove(rows, 'news', -1)).toBe(false);
	expect(canMove(rows, 'world', -1)).toBe(false);
	expect(canMove(rows, 'tech', 1)).toBe(false);
	expect(canMove(rows, 'news', 1)).toBe(true);
});

it('inserts a newly followed topic under its parent after a saved reorder', () => {
	const rows = [api('news', { position: 0 }), api('technology', { parent: 'news', position: 1 }), api('archaeology', { parent: 'news' }), api('anime', { position: 2 })];
	expect(draftsFrom(rows).drafts.map(row => row.id)).toEqual(['news', 'technology', 'archaeology', 'anime']);
});
