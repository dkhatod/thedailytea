import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { PLACED } from '../../server/fixtures';
import type { EditionPageData } from '../../layout/types';
import { ReaderState } from '../state.svelte';
import { onKey, onWheel } from '../input';
import { QUIET_MS } from '../gestures';
import { openAtDefault } from './camera';
import { jumpTo, onGallery, step, zoom, zoomAround } from './navigate';
import { changeMagazineScene } from './magazineScene';

const DATA = {
	slug: 'placed', edition: PLACED, previous: null, next: null, editions: [], hasMore: false
} as EditionPageData;

// Only the native API boundary is replaced. Its update is deliberately deferred:
// a synchronous stand-in hides the gesture latch and self-cancellation bugs.
function nativeScenes() {
	const properties = new Map<string, string>();
	const root = {
		style: {
			setProperty: (key: string, value: string) => properties.set(key, value),
			removeProperty: (key: string) => properties.delete(key)
		},
		dataset: {} as Record<string, string>,
		animate: vi.fn()
	};
	const scenes: { update: () => Promise<void>; skip: ReturnType<typeof vi.fn>; finish: () => void }[] = [];
	vi.stubGlobal('CSS', { supports: () => true });
	vi.stubGlobal('document', {
		documentElement: root,
		startViewTransition: (update: () => Promise<void>) => {
			let finish!: () => void;
			const finished = new Promise<void>((resolve) => { finish = resolve; });
			const skip = vi.fn();
			scenes.push({ update, skip, finish });
			return { ready: Promise.resolve(), finished, skipTransition: skip };
		}
	});
	return { scenes, root, properties };
}

const readers: ReaderState[] = [];
function reader(mode: 'newspaper' | 'single' = 'newspaper') {
	const r = new ReaderState(DATA, null);
	r.load({ matches: false }, 1440);
	r.settings = r.settingsForMode(mode);
	r.viewport = { w: 1440, h: 900 };
	r.pageAt = () => 'A1';
	openAtDefault(r);
	r.animating = false;
	readers.push(r);
	return r;
}

function pinch(r: ReaderState, deltaY: number) {
	onWheel(r, {
		ctrlKey: true, metaKey: false, deltaY, clientX: 500, clientY: 400,
		preventDefault: vi.fn()
	} as unknown as WheelEvent);
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
	for (const r of readers.splice(0)) r.stopMotion();
	vi.useRealTimers();
	vi.unstubAllGlobals();
});

for (const mode of ['newspaper', 'single'] as const) {
	describe(`${mode}: native gallery scene ownership`, () => {
		it('consumes a pinch before its deferred commit and ignores the whole tail', async () => {
			const { scenes } = nativeScenes();
			const r = reader(mode);
			pinch(r, 8);
			expect(r.zoomStop).toBe(true);
			pinch(r, 8);
			expect(scenes).toHaveLength(1);
			expect(scenes[0].skip).not.toHaveBeenCalled();
			await scenes[0].update();
			pinch(r, 8);
			expect(r.gallery).toBe(true);
			expect(r.scene).not.toBeNull();
			expect(scenes[0].skip).not.toHaveBeenCalled();
			expect(r.animating || r.glide).toBe(false);
			vi.advanceTimersByTime(QUIET_MS + 1);
			pinch(r, -8);
			expect(scenes).toHaveLength(2);
			expect(scenes[0].skip).toHaveBeenCalledTimes(1);
		});

		it('opens the pointed thumbnail without cancelling its own callback', async () => {
			const { scenes } = nativeScenes();
			const r = reader(mode);
			r.stop = 'shelf';
			zoomAround(r, 1.2, 500, 400);
			await scenes[0].update();
			expect(r.gallery).toBe(false);
			expect(scenes[0].skip).not.toHaveBeenCalled();
			expect(r.scene).not.toBeNull();
		});

		it('uses the same snapshot policy for a clicked thumbnail', async () => {
			const { scenes } = nativeScenes();
			const r = reader(mode);
			r.stop = 'shelf';
			jumpTo(r, 'B1');
			expect(scenes).toHaveLength(1);
			await scenes[0].update();
			expect(scenes[0].skip).not.toHaveBeenCalled();
			expect(r.activeKeys).toContain('B1');
		});

		it('uses snapshots when Escape opens the gallery and an arrow leaves it', async () => {
			const { scenes } = nativeScenes();
			const r = reader(mode);
			onKey(r, { key: 'Escape', preventDefault: vi.fn() } as unknown as KeyboardEvent);
			expect(scenes).toHaveLength(1);
			await scenes[0].update();
			expect(r.gallery).toBe(true);
			step(r, 1);
			expect(scenes).toHaveLength(2);
			await scenes[1].update();
			expect(r.gallery).toBe(false);
		});

		it('uses snapshots for both zoom-button rung changes', async () => {
			const { scenes } = nativeScenes();
			const r = reader(mode);
			zoom(r, -1);
			expect(scenes).toHaveLength(1);
			await scenes[0].update();
			expect(r.gallery).toBe(true);
			zoom(r, 1);
			expect(scenes).toHaveLength(2);
			await scenes[1].update();
			expect(r.gallery).toBe(false);
			expect(scenes[1].skip).not.toHaveBeenCalled();
		});
	});
}

it('cleans an interrupted reduced scene and protects the next scene from stale completion', async () => {
	const { scenes, root, properties } = nativeScenes();
	const r = reader();
	r.systemStill = true;
	onGallery(r);
	expect(root.dataset.vtReduce).toBe('');
	r.settleScene();
	expect(r.gallery).toBe(true);
	expect(properties.size).toBe(0);
	expect(root.dataset.vtReduce).toBeUndefined();
	// Skipping a native transition does not prevent its deferred callback.
	await scenes[0].update();
	expect(r.gallery).toBe(true);
	r.systemStill = false;
	onGallery(r);
	scenes[0].finish();
	await Promise.resolve();
	expect(properties.has('--vt-duration')).toBe(true);
	expect(root.dataset.vtReduce).toBeUndefined();
	await scenes[1].update();
	scenes[1].finish();
	await Promise.resolve();
	expect(properties.size).toBe(0);
	expect(r.scene).toBeNull();
});

it.each([-1, 1] as const)('a spent ordinary wheel tail preserves the magazine boundary scene (%s)', async (dir) => {
	const { scenes } = nativeScenes();
	const r = reader();
	r.settings = r.settingsForMode('magazine');
	r.gi = dir < 0 ? 0 : r.desk.groups.length - 1;
	r.cam = r.frameGroup(r.gi);
	vi.stubGlobal('requestAnimationFrame', vi.fn());
	const wheel = (amount: number) => onWheel(r, {
		ctrlKey: false, metaKey: false, deltaX: 0, deltaY: dir * amount,
		preventDefault: vi.fn()
	} as unknown as WheelEvent);
	wheel(120);
	expect(scenes).toHaveLength(1);
	wheel(-15);
	expect(scenes[0].skip).not.toHaveBeenCalled();
	expect(scenes).toHaveLength(1);
	wheel(15);
	expect(scenes[0].skip).not.toHaveBeenCalled();
	await scenes[0].update();
	wheel(15);
	expect(scenes[0].skip).not.toHaveBeenCalled();
	expect(scenes).toHaveLength(1);
	expect(r.cover).toBe(true);
	// A new strong push after the tail fades must work without 220 ms silence.
	wheel(120);
	expect(scenes[0].skip).toHaveBeenCalledTimes(1);
	expect(scenes).toHaveLength(2);
});

it('releases the magazine contract on teardown too', () => {
	const { root } = nativeScenes();
	const r = reader();
	changeMagazineScene(r, () => { r.cover = true; });
	expect(root.dataset.vtMagazine).toBe('close-back');
	r.stopMotion();
	expect(r.cover).toBe(true);
	expect(root.dataset.vtMagazine).toBeUndefined();
});
