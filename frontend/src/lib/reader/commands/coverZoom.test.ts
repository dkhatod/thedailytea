import { afterEach, describe, expect, it, vi } from 'vitest';
import { PLACED } from '../../server/fixtures';
import type { EditionPageData } from '../../layout/types';
import { ReaderState } from '../state.svelte';
import { openFromCover, toggleZoomAt, zoom, zoomAround } from './navigate';

function reader(reduced = true) {
	const r = new ReaderState({ slug: 'placed', edition: PLACED, previous: null, next: null, editions: [], hasMore: false } as EditionPageData, null);
	r.load({ matches: reduced }, 1440);
	r.settings = r.settingsForMode('magazine');
	r.cover = true;
	r.stop = 'group';
	r.cam = r.frameCover();
	return r;
}

afterEach(() => vi.unstubAllGlobals());

describe('magazine cover zoom', () => {
	it('Gecko freezes the cover and lands on the pointed page without self-cancelling', async () => {
		const r = reader(false);
		const before = { ...r.cam };
		const dataset: Record<string, string> = {};
		let update!: () => Promise<void>;
		let finish!: () => void;
		const skipTransition = vi.fn();
		vi.stubGlobal('CSS', { supports: () => true });
		vi.stubGlobal('document', {
			documentElement: { dataset, style: { setProperty: vi.fn(), removeProperty: vi.fn() } },
			startViewTransition: (callback: () => Promise<void>) => {
				update = callback;
				return { finished: new Promise<void>((resolve) => { finish = resolve; }), skipTransition };
			}
		});
		vi.stubGlobal('requestAnimationFrame', vi.fn());
		const after = vi.spyOn(r, 'after').mockImplementation(() => {});
		openFromCover(r, 2);
		expect(dataset.vtCoverZoom).toBe('');
		expect(r.cam).toEqual(before);
		expect(r.cover).toBe(true);
		await update();
		expect(r.cover).toBe(false);
		expect(r.gi).toBe(r.groupFor(2));
		expect(r.cam).toEqual(r.frameCurrent());
		expect(r.animating || r.glide).toBe(false);
		expect(r.hero).toBeNull();
		expect(skipTransition).not.toHaveBeenCalled();
		expect(after.mock.calls.some(([key]) => key === 'coverOpen')).toBe(false);
		finish();
		await Promise.resolve();
		expect(dataset.vtCoverZoom).toBeUndefined();
	});
	it('toolbar zoom opens the last focused spread instead of magnifying the cover', () => {
		const r = reader();
		r.lastFocusIndex = 1;
		zoom(r, 1);
		expect(r.cover).toBe(false);
		expect(r.gi).toBe(1);
	});

	it.each(['pinch', 'double tap'])('%s opens the pointed thumbnail using the cover landing', (input) => {
		const r = reader();
		const thumb = { getBoundingClientRect: () => ({ width: 0 }) };
		const hit = { closest: () => thumb };
		const elementFromPoint = vi.fn(() => hit);
		vi.stubGlobal('document', { elementFromPoint });
		vi.stubGlobal('requestAnimationFrame', vi.fn());
		r.host = {
			getBoundingClientRect: () => ({ left: 30, top: 40 }),
			querySelectorAll: () => [{}, {}, thumb]
		} as unknown as HTMLDivElement;
		r.lastToggleAt = -1000;
		if (input === 'pinch') zoomAround(r, 1.2, 100, 200);
		else toggleZoomAt(r, 100, 200);
		expect(elementFromPoint).toHaveBeenCalledWith(130, 240);
		expect(r.cover).toBe(false);
		expect(r.gi).toBe(r.groupFor(2));
		if (input === 'pinch') expect(r.zoomStop).toBe(true);
	});

	it('uses the same thumbnail zoom and delayed open as clicking in ordinary motion', () => {
		const clicked = reader(false);
		const pinched = reader(false);
		const thumb = { getBoundingClientRect: () => ({ left: 100, top: 200, width: 80, height: 100 }) };
		const host = {
			getBoundingClientRect: () => ({ left: 30, top: 40 }),
			querySelectorAll: () => [{}, {}, thumb]
		} as unknown as HTMLDivElement;
		clicked.host = host;
		pinched.host = host;
		vi.stubGlobal('document', { elementFromPoint: () => ({ closest: () => thumb }) });
		const clickAfter = vi.spyOn(clicked, 'after').mockImplementation(() => {});
		const pinchAfter = vi.spyOn(pinched, 'after').mockImplementation(() => {});
		openFromCover(clicked, 2, thumb as unknown as HTMLElement);
		zoomAround(pinched, 1.2, 100, 200);
		expect(pinched.cover).toBe(true);
		expect(pinched.cam).toEqual(clicked.cam);
		expect(pinchAfter.mock.calls.find(([key]) => key === 'coverOpen')?.slice(0, 2))
			.toEqual(clickAfter.mock.calls.find(([key]) => key === 'coverOpen')?.slice(0, 2));
	});

	it('pinching cover whitespace returns to the last focus instead of magnifying blank paper', () => {
		const r = reader();
		r.lastFocusIndex = 1;
		vi.stubGlobal('document', { elementFromPoint: () => null });
		zoomAround(r, 1.2, 0, 0);
		expect(r.cover).toBe(false);
		expect(r.gi).toBe(1);
	});
});
