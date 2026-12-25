import { afterEach, describe, expect, it } from 'vitest';
import { watchMask } from './picture-watch';

class FakeImage {
	static fail = false;
	onload: (() => void) | null = null;
	onerror: (() => void) | null = null;
	set src(_value: string) {
		queueMicrotask(() => (FakeImage.fail ? this.onerror?.() : this.onload?.()));
	}
}

const original = globalThis.Image;

afterEach(() => {
	globalThis.Image = original;
});

describe('the CSS mask failure diagnostic', () => {
	it('reports a failed cut-out or mask preload and clears when a new source loads', async () => {
		globalThis.Image = FakeImage as unknown as typeof Image;
		FakeImage.fail = true;
		const states: boolean[] = [];
		const action = watchMask(null as unknown as HTMLElement, {
			src: '/cutouts/missing.webp',
			set: (value) => states.push(value)
		});
		await Promise.resolve();
		await Promise.resolve();
		expect(states.at(-1)).toBe(true);
		FakeImage.fail = false;
		action.update({ src: '/cutouts/held.webp', set: (value) => states.push(value) });
		await Promise.resolve();
		await Promise.resolve();
		expect(states.at(-1)).toBe(false);
		action.update({ src: null, set: (value) => states.push(value) });
		expect(states.at(-1)).toBe(false);
		action.destroy();
	});
});
