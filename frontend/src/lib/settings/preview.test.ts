import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createPreview, type PreviewAnswer, type PreviewState } from './preview';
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
	const calls: { layout: unknown; signal: AbortSignal; resolve: (answer: PreviewAnswer) => void }[] = [];
	const send = (layout: unknown, signal: AbortSignal) =>
		new Promise<PreviewAnswer>((resolve) => {
			calls.push({ layout, signal, resolve });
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

	it('says so when a compose passes the budget, and keeps the drawing', async () => {
		const { calls, send } = transport();
		const preview = createPreview({ send, onstate, budget: 1500 });
		preview.now(draft(1));
		calls[0].resolve({ ok: true, detail: detail(4), ms: 2400 });
		await vi.runAllTimersAsync();
		expect(last().status).toBe('slow');
		expect(last().edition?.number).toBe(4);
		expect(last().message).toContain('takes a moment');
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
