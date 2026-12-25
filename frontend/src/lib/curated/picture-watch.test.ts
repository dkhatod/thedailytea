import { afterEach, describe, expect, it } from 'vitest';
import { watchImage, watchMask } from './picture-watch';

class FakeImage {
	static fail = false;
	static sources: string[] = [];
	onload: (() => void) | null = null;
	onerror: (() => void) | null = null;
	set src(value: string) {
		FakeImage.sources.push(value);
		queueMicrotask(() => (FakeImage.fail ? this.onerror?.() : this.onload?.()));
	}
}

class FakeNode {
	readonly img: { complete: boolean; naturalWidth: number } | null;
	constructor(withImg: boolean) {
		this.img = withImg ? { complete: false, naturalWidth: 0 } : null;
	}
	addEventListener() {}
	removeEventListener() {}
	querySelector(selector: string) {
		return selector === 'img' ? this.img : null;
	}
}

const original = globalThis.Image;

afterEach(() => {
	globalThis.Image = original;
});

describe('a picture load failure', () => {
	it('reports a failed stored rendition for both img and ground background paths', async () => {
		globalThis.Image = FakeImage as unknown as typeof Image;
		FakeImage.fail = true;
		FakeImage.sources = [];
		for (const withImg of [true, false]) {
			const states: boolean[] = [];
			const node = new FakeNode(withImg) as unknown as HTMLElement;
			const action = watchImage(node, {
				src: '/api/editions/e1/pictures/held.webp',
				set: (value) => states.push(value)
			});
			await Promise.resolve();
			await Promise.resolve();
			expect(states.at(-1)).toBe(true);
			expect(FakeImage.sources).toContain('/api/editions/e1/pictures/held.webp');
			action.destroy();
		}
	});

	it('clears a load failure when a new stored source loads or none is stated', async () => {
		globalThis.Image = FakeImage as unknown as typeof Image;
		FakeImage.fail = true;
		const states: boolean[] = [];
		const node = new FakeNode(false) as unknown as HTMLElement;
		const action = watchImage(node, {
			src: '/api/editions/e1/pictures/missing.webp',
			set: (value) => states.push(value)
		});
		await Promise.resolve();
		await Promise.resolve();
		expect(states.at(-1)).toBe(true);
		FakeImage.fail = false;
		action.update({
			src: '/api/editions/e1/pictures/held.webp',
			set: (value) => states.push(value)
		});
		await Promise.resolve();
		await Promise.resolve();
		expect(states.at(-1)).toBe(false);
		action.update({ src: null, set: (value) => states.push(value) });
		expect(states.at(-1)).toBe(false);
		action.destroy();
	});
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
