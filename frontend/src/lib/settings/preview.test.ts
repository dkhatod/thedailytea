import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createPreview, type PreviewAnswer, type PreviewMode, type PreviewState } from './preview';
import type { EditionDetailDto } from '../api/editions';

const detail = (number: number) =>
	({
		id: `edition-${number}`,
		profile_id: 'paper-1',
		number,
		composed_at: '2026-11-01T11:00:00Z',
		status: 'ready',
		frozen_layout: { sections: [] },
		frozen_sources: {},
		cut_window_count: 0,
		cut_seen_count: 0,
		items: []
	}) as unknown as EditionDetailDto;

/** A send that answers when the test says so, and records every call. */
function transport() {
	const calls: {
		layout: unknown;
		mode: PreviewMode;
		section: string | null;
		signal: AbortSignal;
		resolve: (answer: PreviewAnswer) => void;
	}[] = [];
	const send = (
		layout: unknown,
		mode: PreviewMode,
		section: string | null,
		signal: AbortSignal
	) =>
		new Promise<PreviewAnswer>((resolve) => {
			calls.push({ layout, mode, section, signal, resolve });
		});
	return { calls, send };
}

const draft = (pages: number) => ({ sections: [{ key: 'front', pages }] });

let states: PreviewState[] = [];
const onstate = (state: PreviewState) => states.push(state);
const last = () => states[states.length - 1];

beforeEach(() => {
	vi.useFakeTimers();
	states = [];
});
afterEach(() => {
	vi.useRealTimers();
});

describe('the preview policy', () => {
	it('coalesces a burst of edits into one compose', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, delay: 400 });
		preview.edit(draft(1));
		preview.edit(draft(2));
		preview.edit(draft(3));
		await vi.advanceTimersByTimeAsync(399);
		expect(calls).toHaveLength(0);
		expect(last().status).toBe('waiting');
		await vi.advanceTimersByTimeAsync(1);
		expect(calls).toHaveLength(1);
		expect(calls[0].layout).toEqual(draft(3));
		expect(last().status).toBe('composing');
	});

	it('draws the answer, and remembers how long it took', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, paperName: 'My Paper' });
		preview.now(draft(1));
		calls[0].resolve({ ok: true, detail: detail(7), ms: 240 });
		await vi.runAllTimersAsync();
		expect(last()).toMatchObject({ status: 'ready', ms: 240, message: null });
		expect(last().edition?.number).toBe(7);
		expect(last().edition?.paperName).toBe('My Paper');
	});

	it('cancels the request in flight when a newer draft arrives', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, delay: 10 });
		preview.now(draft(1));
		preview.now(draft(2));
		expect(calls).toHaveLength(2);
		expect(calls[0].signal.aborted).toBe(true);
		expect(calls[1].signal.aborted).toBe(false);
	});

	it('drops a stale answer, even from a transport that cannot abort', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(1));
		preview.now(draft(2));
		// The first request answers late, after the second was asked for.
		calls[0].resolve({ ok: true, detail: detail(1), ms: 100 });
		await vi.runAllTimersAsync();
		expect(last().edition).toBeNull();
		calls[1].resolve({ ok: true, detail: detail(2), ms: 100 });
		await vi.runAllTimersAsync();
		expect(last().edition?.number).toBe(2);
	});

	it('keeps the last good drawing when a compose fails', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(1));
		calls[0].resolve({ ok: true, detail: detail(3), ms: 120 });
		await vi.runAllTimersAsync();

		preview.now(draft(2));
		calls[1].resolve({ ok: false, message: 'The composer is busy.' });
		await vi.runAllTimersAsync();
		expect(last()).toMatchObject({ status: 'failed', message: 'The composer is busy.' });
		expect(last().edition?.number).toBe(3);
	});

	it('keeps a slow drawing without an unnecessary message', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, budget: 1500 });
		preview.now(draft(1));
		calls[0].resolve({ ok: true, detail: detail(4), ms: 2400 });
		await vi.runAllTimersAsync();
		expect(last().status).toBe('slow');
		expect(last().edition?.number).toBe(4);
		expect(last().message).toBeNull();
	});

	it('does not compose a draft that is already drawn', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(1));
		calls[0].resolve({ ok: true, detail: detail(1), ms: 100 });
		await vi.runAllTimersAsync();
		preview.now(draft(1));
		expect(calls).toHaveLength(1);
		expect(last().status).toBe('ready');
	});

	it('asks the fullest question, and keeps both drawings', async () => {
		// The reader switches tabs to see the shape instead of today's harvest.
		// Both answers belong to the same draft, so neither is worth re-composing.
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(4));
		calls[0].resolve({ ok: true, detail: detail(1), ms: 100 });
		await vi.runAllTimersAsync();
		expect(last().mode).toBe('today');

		preview.show('fullest', draft(4));
		expect(calls).toHaveLength(2);
		expect(calls[1].mode).toBe('fullest');
		calls[1].resolve({ ok: true, detail: detail(2), ms: 100 });
		await vi.runAllTimersAsync();
		expect(last().mode).toBe('fullest');
		expect(last().edition?.number).toBe(2);

		preview.show('today', draft(4));
		expect(calls).toHaveLength(2);
		expect(last().mode).toBe('today');
		expect(last().edition?.number).toBe(1);
	});

	it('carries the fill reading that came with the drawing', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(4));
		calls[0].resolve({
			ok: true,
			ms: 100,
			detail: {
				...detail(1),
				fill: [
					{
						section_key: 'books',
						title: 'Books',
						pages_allowance: 4,
						pages_used: 2,
						starts_on: 'C1',
						items_placed: 9,
						items_available: 9,
						quiet: false
					}
				]
			} as unknown as EditionDetailDto
		});
		await vi.runAllTimersAsync();
		expect(last().fill).toEqual([
			{
				sectionKey: 'books',
				title: 'Books',
				allowance: 4,
				used: 2,
				startsOn: 'C1',
				placed: 9,
				available: 9,
				quiet: false,
				heldBack: []
			}
		]);
	});

	it('carries what a section held back, and re-shows it with the drawing', async () => {
		// The counts are the composer's own (ADR-0070), scoped to the section.
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(4));
		calls[0].resolve({
			ok: true,
			ms: 100,
			detail: {
				...detail(1),
				fill: [
					{
						section_key: 'front',
						title: 'Front Page',
						pages_allowance: 1,
						pages_used: 1,
						items_placed: 1,
						items_available: 3,
						quiet: false,
						held_back: [
							{ source: 'long-margin', name: 'The Long Margin', paid: 1, unverified: 3 },
							{ source: 'broken', unverified: 1 }
						]
					}
				]
			} as unknown as EditionDetailDto
		});
		await vi.runAllTimersAsync();
		expect(last().fill[0].heldBack).toEqual([
			{ source: 'long-margin', name: 'The Long Margin', paid: 1, unverified: 3 },
			{ source: 'broken', name: 'broken', paid: 0, unverified: 1 }
		]);

		// A drawing already made for this draft is shown again without a compose.
		preview.edit(draft(4));
		await vi.runAllTimersAsync();
		expect(calls).toHaveLength(1);
		expect(last().fill[0].heldBack).toHaveLength(2);
	});

	it('counts a quiet section as a drawing, not a failure', async () => {
		// "0 of 4 pages" is an answer. The pane must show it, not "unavailable".
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate });
		preview.now(draft(4));
		calls[0].resolve({
			ok: true,
			ms: 100,
			detail: {
				...detail(1),
				fill: [
					{
						section_key: 'books',
						title: 'Books',
						pages_allowance: 4,
						pages_used: 0,
						items_placed: 0,
						items_available: 0,
						quiet: true
					}
				]
			} as unknown as EditionDetailDto
		});
		await vi.runAllTimersAsync();
		expect(last().status).toBe('ready');
		expect(last().fill[0]).toMatchObject({ quiet: true, used: 0, allowance: 4 });
	});

	it('dispose drops the timer and the request in flight', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, delay: 10 });
		preview.edit(draft(1));
		preview.dispose();
		await vi.advanceTimersByTimeAsync(100);
		expect(calls).toHaveLength(0);

		preview.now(draft(2));
		preview.dispose();
		expect(calls[0].signal.aborted).toBe(true);
	});
});
