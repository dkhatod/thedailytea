/**
 * Seeds for a drawing that must come out the same every time.
 *
 * A mark's place is a pure function of its own id, never of a global layout
 * pass, so adding a source can never move another one.
 */

/** xmur3-style string hash to an unsigned 32-bit integer. */
export function hash32(text: string): number {
	let h = 1779033703 ^ text.length;
	for (let i = 0; i < text.length; i++) {
		h = Math.imul(h ^ text.charCodeAt(i), 3432918353);
		h = (h << 13) | (h >>> 19);
	}
	h = Math.imul(h ^ (h >>> 16), 2246822507);
	h = Math.imul(h ^ (h >>> 13), 3266489909);
	return (h ^ (h >>> 16)) >>> 0;
}

/** mulberry32: small, fast, seedable. */
export function rng(seed: number): () => number {
	let a = seed >>> 0;
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

/** An endless, reproducible stream of numbers for one id and purpose. */
export function streamFor(id: string, purpose = ''): () => number {
	return rng(hash32(`atlas-v1:${purpose}:${id}`));
}
